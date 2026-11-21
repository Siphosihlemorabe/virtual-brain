"""Real runs of the agents (slice 1, M2c). Not part of the app.

Uses a throwaway SQLite database and the claude CLI (your Claude Code login), so nothing touches your dev database
or .env. Full results go to data/validation/runs/ (git-ignored: they can contain course content).

    cd backend
    uv run python ../tools/validation/run_agents.py eval                                   # the Reviewer's quality bar
    uv run python ../tools/validation/run_agents.py lecture ../data/validation/lecture.txt  # one lecture, end to end

Another model for some prompts:  VB_LLM_PROMPT_MODELS='{"tutor": "claude-sonnet-5"}' uv run python ...
"""

import argparse
import json
import os
import sys
import tempfile
import time
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
OUT = ROOT / "data" / "validation" / "runs"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("eval", help="score the Reviewer on backend/tests/eval/reviewer_cases.json")
    lecture = sub.add_parser("lecture", help="import a transcript and run every segment through the agents")
    lecture.add_argument("file", type=Path)
    lecture.add_argument("--exam", default="CLF-C02", help="exam outline code, or 'none' for dynamic mode")
    args = parser.parse_args()

    # Settings are read once, on first use, so the environment must be set before anything from vb is imported.
    database = Path(tempfile.mkdtemp(prefix="vb-run-")) / "run.sqlite"
    os.environ["VB_DATABASE_URL"] = f"sqlite:///{database.as_posix()}"
    os.environ.setdefault("VB_LLM_PROVIDER", "claude_cli")
    os.environ["VB_ENVIRONMENT"] = "dev"
    migrate(os.environ["VB_DATABASE_URL"])

    started = time.monotonic()
    result = run_eval() if args.command == "eval" else run_lecture(args.file, args.exam)
    result["seconds"] = round(time.monotonic() - started, 1)
    result["models"] = models_used()

    OUT.mkdir(parents=True, exist_ok=True)
    name = args.command if args.command == "eval" else args.file.stem
    path = OUT / f"{datetime.now():%Y%m%d-%H%M%S}-{name}.json"
    path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"\ntook {result['seconds']} s; full results: {path}")


def migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")


def models_used() -> dict[str, str]:
    from vb.core.config import get_settings
    from vb.llm.service import model_for

    settings = get_settings()
    return {p: model_for(p, settings) for p in ("planner", "tutor", "tutor_fix", "reviewer_blind")}


def run_eval() -> dict[str, Any]:
    from vb.agents.evaluation import load_set, score
    from vb.core.config import get_settings
    from vb.core.db import session_maker
    from vb.core.jobs import repository as jobs
    from vb.core.jobs.runner import JobContext
    from vb.llm import repository as llm_calls
    from vb.llm.service import provider_from_settings

    with session_maker()() as session:
        job = jobs.enqueue(session, "evaluate_reviewer", {})
        session.commit()

        def log(agent: str, kind: str, message: str) -> None:
            jobs.add_log(session, job.id, agent, kind, message)
            session.commit()
            print(f"  {message}")

        ctx = JobContext(session=session, job_id=job.id, log=log)
        report = score(ctx, provider_from_settings(get_settings()), load_set())
        session.commit()
        print("\n" + report.summary())
        calls = llm_calls.calls_for_job(session, job.id)
        return {
            "command": "eval",
            "summary": report.summary(),
            "results": [vars(r) for r in report.results],
            "calls": call_totals(calls),
        }


def run_lecture(file: Path, exam: str) -> dict[str, Any]:
    from fastapi.testclient import TestClient
    from sqlalchemy import select

    from vb.core.config import get_settings
    from vb.core.db import session_maker
    from vb.core.jobs import repository as jobs
    from vb.core.jobs.handlers import HANDLERS
    from vb.core.jobs.models import JobRecord
    from vb.core.jobs.runner import run_pending
    from vb.courses.repository import concepts_for, prerequisites_for, task_statements_for_course
    from vb.llm import repository as llm_calls
    from vb.main import create_app
    from vb.quiz.repository import items_for_segment
    from vb.seed import seed

    with session_maker()() as session:
        seed(session, get_settings())
        session.commit()

    # Import through the real API, exactly as the web app does (this also queues the jobs).
    with TestClient(create_app()) as client:
        course = client.post(
            "/v1/courses", json={"name": "Validation run", "exam_code": None if exam == "none" else exam}
        ).json()
        response = client.post(
            f"/v1/courses/{course['id']}/lectures/upload",
            data={"title": file.stem, "permission_confirmed": "true"},
            files={"file": (file.name, file.read_bytes())},
        )
        if response.status_code != 201:
            sys.exit(f"import failed: {response.status_code} {response.text}")
        lecture = response.json()
        segments = client.get(f"/v1/lectures/{lecture['id']}/segments").json()
    print(f"imported {file.name}: {len(segments)} segment(s); running the agents...")

    course_id = uuid.UUID(course["id"])
    with session_maker()() as session:
        run_pending(session, HANDLERS)
        statements = {t.id: t.code for t in task_statements_for_course(session, course_id)}
        concepts = concepts_for(session, course_id)
        names = {c.id: c.name for c in concepts}
        out_segments = []
        all_calls = []
        for segment in segments:
            [job] = [
                j
                for j in session.scalars(select(JobRecord).where(JobRecord.kind == "process_segment"))
                if j.payload["segment_id"] == segment["id"]
            ]
            log = [(line.agent, line.kind, line.message) for line in jobs.logs_for(session, job.id)]
            items = items_for_segment(session, uuid.UUID(segment["id"]))
            calls = llm_calls.calls_for_job(session, job.id)
            all_calls += calls
            out_segments.append(
                {
                    "position": segment["position"],
                    "job": {"status": job.status, "attempts": job.attempts, "error": job.error},
                    "log": log,
                    "items": [i.model_dump() for i in items],
                    "calls": call_totals(calls),
                }
            )
            print(f"\n--- segment {segment['position']}: job {job.status} after {job.attempts} attempt(s)")
            for agent, kind, message in log:
                print(f"  {agent:<12} {kind:<8} {message}")
            print(f"  questions: {dict(Counter(i.status for i in items))}")

        print("\nconcepts:")
        for c in concepts:
            print(f"  {c.name}  [{statements.get(c.task_statement_id, 'outside the exam')}]")
        links = prerequisites_for(session, course_id)
        for link in links:
            print(f"  link: {names[link.concept_id]} requires {names[link.requires_id]} ({link.status})")
        totals = call_totals(all_calls)
        print(f"\nmodel calls: {totals}")
        return {
            "command": "lecture",
            "file": file.name,
            "segments": out_segments,
            "concepts": [{"name": c.name, "task_statement": statements.get(c.task_statement_id)} for c in concepts],
            "links": [(names[link.concept_id], names[link.requires_id], link.status) for link in links],
            "calls": totals,
        }


def call_totals(calls: list[Any]) -> dict[str, Any]:
    return {
        "count": len(calls),
        "failed": sum(1 for c in calls if not c.ok),
        "by_prompt": dict(Counter(c.prompt_id for c in calls)),
        "input_tokens": sum(c.input_tokens for c in calls),
        "output_tokens": sum(c.output_tokens for c in calls),
        "seconds_in_model": round(sum(c.latency_ms for c in calls) / 1000, 1),
        "cost_usd_at_list_price": round(sum(c.cost_usd or 0 for c in calls), 4),
    }


if __name__ == "__main__":
    main()
