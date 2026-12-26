"""Real runs of the agents (slice 1, M2c and M2d). Not part of the app.

Uses a throwaway SQLite database and the claude CLI (your Claude Code login), so nothing touches your dev database
or .env. Full results go to data/validation/runs/ (git-ignored: they can contain course content).

    cd backend
    uv run python ../tools/validation/run_agents.py eval                                   # the Reviewer's quality bar
    uv run python ../tools/validation/run_agents.py lecture ../data/validation/lecture.txt  # one lecture, end to end
    uv run python ../tools/validation/run_agents.py planner [extra transcripts]           # concept stability (M2d)
    uv run python ../tools/validation/run_agents.py audit [lectures]                      # checklist to mark (M3c)
    uv run python ../tools/validation/run_agents.py audit-score ../data/validation/audit-….md

Another model for some prompts:  VB_LLM_PROMPT_MODELS='{"tutor": "claude-sonnet-5"}' uv run python ...
An older prompt version:          VB_LLM_PROMPT_VERSIONS='{"planner": 1}' uv run python ...
"""

import argparse
import json
import os
import sys
import tempfile
import time
import uuid
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
OUT = ROOT / "data" / "validation" / "runs"
DEMO_LECTURES = BACKEND / "tests" / "fixtures" / "demo_lectures"  # our own words: safe to audit and spoil


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("eval", help="score the Reviewer on backend/tests/eval/reviewer_cases.json")
    lecture = sub.add_parser("lecture", help="import a transcript and run every segment through the agents")
    lecture.add_argument("file", type=Path)
    lecture.add_argument("--exam", default="CLF-C02", help="exam outline code, or 'none' for dynamic mode")
    planner = sub.add_parser("planner", help="run the Planner several times on the same segments: concept stability")
    planner.add_argument("files", type=Path, nargs="*", help="transcripts to add to the evaluation set's four")
    planner.add_argument("--runs", type=at_least_two, default=3, help="runs per transcript (2 or more)")
    audit = sub.add_parser("audit", help="run lectures through the agents and write a checklist of live questions")
    audit.add_argument("files", type=Path, nargs="*", help=f"lectures (default: all in {DEMO_LECTURES.name}/)")
    audit_score = sub.add_parser("audit-score", help="score a marked checklist against the 95%% bar")
    audit_score.add_argument("checklist", type=Path)
    args = parser.parse_args()
    if args.command == "audit-score":  # reads a file only: no database, no model
        run_audit_score(args.checklist)
        return
    if args.command == "planner":
        names = [f.name for f in args.files]
        repeated = sorted({n for n in names if names.count(n) > 1})
        if repeated:  # each file is one source, named by its file name; two with one name would be merged
            parser.error(f"two transcripts share a file name: {', '.join(repeated)}")

    # Settings are read once, on first use, so the environment must be set before anything from vb is imported.
    database = Path(tempfile.mkdtemp(prefix="vb-run-")) / "run.sqlite"
    os.environ["VB_DATABASE_URL"] = f"sqlite:///{database.as_posix()}"
    os.environ.setdefault("VB_LLM_PROVIDER", "claude_cli")
    os.environ["VB_ENVIRONMENT"] = "dev"

    from vb.core.config import get_settings
    from vb.llm.service import check_prompt_pins

    try:
        check_prompt_pins(get_settings())  # a typo in a pin stops here, before any model call
    except ValueError as e:
        parser.error(str(e))
    migrate(os.environ["VB_DATABASE_URL"])

    started = time.monotonic()
    if args.command == "eval":
        result = run_eval()
    elif args.command == "planner":
        result = run_planner(args.files, args.runs)
    elif args.command == "audit":
        result = run_audit(args.files or sorted(DEMO_LECTURES.glob("*.txt")))
    else:
        result = run_lecture(args.file, args.exam)
    result["seconds"] = round(time.monotonic() - started, 1)
    result["prompts_used"] = prompts_used()

    OUT.mkdir(parents=True, exist_ok=True)
    name = args.file.stem if args.command == "lecture" else args.command
    path = OUT / f"{datetime.now():%Y%m%d-%H%M%S}-{name}.json"
    path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(f"\nprompts used: {result['prompts_used']}")
    print(f"took {result['seconds']} s; full results: {path}")


def at_least_two(text: str) -> int:
    """--runs: agreement compares runs with each other, so it needs at least two."""
    value = int(text)
    if value < 2:
        raise argparse.ArgumentTypeError("needs at least 2 runs to compare")
    return value


def migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")


def prompts_used() -> list[str]:
    """Every prompt version and model that was really called, from the call log (not worked out again)."""
    from sqlalchemy import select

    from vb.core.db import session_maker
    from vb.llm.models import LLMCallRecord

    with session_maker()() as session:
        rows = session.execute(
            select(LLMCallRecord.prompt_id, LLMCallRecord.prompt_version, LLMCallRecord.model).distinct()
        )
        return sorted(f"{prompt}.v{version} on {model}" for prompt, version, model in rows)


@contextmanager
def job_context(session: Any, kind: str, echo: bool = False) -> Iterator[Any]:
    """A job for the tool's own work: its log and model calls are recorded against it, and it is finished at the
    end, so a later worker never finds it queued (it has no handler)."""
    from vb.core.jobs import repository as jobs
    from vb.core.jobs.runner import JobContext

    job = jobs.enqueue(session, kind, {})
    jobs.claim(session, job.id)
    session.commit()

    def log(agent: str, log_kind: str, message: str) -> None:
        jobs.add_log(session, job.id, agent, log_kind, message)
        session.commit()
        if echo:
            print(f"  {message}")

    try:
        yield JobContext(session=session, job_id=job.id, log=log)
    except Exception as e:
        session.rollback()
        jobs.fail(session, job.id, f"{type(e).__name__}: {e}", final=True)  # a one-off: never retried
        session.commit()
        raise
    jobs.finish(session, job.id)
    session.commit()


def run_planner(files: list[Path], runs: int) -> dict[str, Any]:
    """Each run gets a fresh course, so no run can reuse another's concepts; segments within a run share one.

    A run that fails (a model call timing out) is recorded as missing; the other runs carry on and are scored.
    """
    from vb.accounts.repository import get_or_create_learner_by_email
    from vb.agents.evaluation import load_set
    from vb.agents.planner import plan
    from vb.agents.stability import agreement, uncoverable_share
    from vb.core.config import get_settings
    from vb.core.db import session_maker
    from vb.courses import repository as courses
    from vb.courses.transcripts import Cue, detect_format, parse, split_into_segments
    from vb.llm.provider import LLMError
    from vb.llm.service import provider_from_settings
    from vb.seed import seed

    # Evaluation transcripts are named by their id (no extension); files by their full name, so they can't clash.
    sources: dict[str, list[list[Any]]] = {
        t.id: [[Cue(line.start, line.end, line.text) for line in t.lines]] for t in load_set().transcripts
    }
    for file in files:
        sources[file.name] = split_into_segments(parse(file.read_bytes(), detect_format(file.name)))

    provider = provider_from_settings(get_settings())
    found: dict[str, list[list[list[str]]]] = {name: [] for name in sources}  # source -> run -> segment -> names
    failed: list[dict[str, Any]] = []
    with session_maker()() as session:
        seed(session, get_settings())
        session.commit()
        owner = get_or_create_learner_by_email(session, get_settings().dev_learner_email)  # owns every run's course
        skeleton_id = courses.skeleton_id_for(session, "CLF-C02")
        for run in range(1, runs + 1):
            for name, segments in sources.items():
                course = courses.create_course(session, owner.id, f"{name} run {run}", None, skeleton_id)
                lecture = courses.create_lecture(session, course.id, name, "text", segments)
                session.commit()
                try:
                    with job_context(session, "planner_stability") as ctx:
                        names = [
                            [c.name for c in plan(ctx, provider, course, s)]
                            for s in courses.segments_for(session, lecture.id)
                        ]
                except LLMError as e:
                    failed.append({"source": name, "run": run, "error": str(e)})
                    print(f"run {run} {name}: FAILED, recorded as missing ({e})")
                    continue
                found[name].append(names)
                print(f"run {run} {name}: {names}")

    per_segment = []
    for name, by_run in found.items():
        for position in range(len(sources[name])):
            names_by_run = [run[position] for run in by_run]  # successful runs only
            per_segment.append(
                {
                    "source": name,
                    "segment": position,
                    "runs_scored": len(names_by_run),
                    "agreement": agreement(names_by_run),  # None if fewer than two runs succeeded
                    "counts": [len(n) for n in names_by_run],
                    "names": names_by_run,
                }
            )
    counts = [count for row in per_segment for count in row["counts"]]
    scored = [row["agreement"] for row in per_segment if row["agreement"] is not None]
    summary = {
        "mean_agreement": round(sum(scored) / len(scored), 3) if scored else None,
        "segments_scored": f"{len(scored)} of {len(per_segment)}",
        "mean_concepts_per_segment": round(sum(counts) / len(counts), 2) if counts else 0,
        "uncoverable_share": uncoverable_share(counts),
        "failed_runs": len(failed),
    }
    print("\nper segment (agreement, concepts per run):")
    for row in per_segment:
        print(f"  {row['source']} #{row['segment']}: {row['agreement']}  {row['counts']}")
    print(f"\nsummary: {summary}")
    return {"command": "planner", "runs": runs, "summary": summary, "segments": per_segment, "failed": failed}


def run_audit(files: list[Path]) -> dict[str, Any]:
    """Each lecture through the whole pipeline, then every live question into a checklist for a person to mark."""
    from vb.agents.audit import AuditQuestion, checklist

    questions = []
    lectures = []
    for file in files:
        lecture = run_lecture(file, "CLF-C02")
        lectures.append({"file": file.name, "calls": lecture["calls"]})
        for segment in lecture["segments"]:
            for item in segment["items"]:
                if item["status"] == "live":
                    questions.append(
                        AuditQuestion(
                            source=file.name,
                            segment=segment["position"],
                            item_id=str(item["id"]),
                            question=item["question"],
                            options=item["options"],
                            key_index=item["key_index"],
                            quote=item["cited_quote"],
                            start=item["cited_start_s"],
                            end=item["cited_end_s"],
                        )
                    )
    path = ROOT / "data" / "validation" / f"audit-{datetime.now():%Y%m%d-%H%M%S}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(checklist(questions), encoding="utf-8")
    print(f"\n{len(questions)} live question(s) to audit: {path}")
    return {"command": "audit", "checklist": str(path), "questions": len(questions), "lectures": lectures}


def run_audit_score(checklist_file: Path) -> None:
    from vb.agents.audit import BAR, score

    result = score(checklist_file.read_text(encoding="utf-8"))
    share = f"{result.share:.0%}" if result.share is not None else "nothing marked yet"
    print(f"marked {result.marked} of {result.questions}; correct and answerable: {result.correct} ({share})")
    for item_id in result.wrong_ids:
        print(f"  wrong or unanswerable: {item_id}")
    verdict = "PASSES" if result.passes else "does not pass yet" if result.marked < result.questions else "FAILS"
    print(f"F6 bar ({BAR:.0%} of live questions correct and answerable): {verdict}")


def run_eval() -> dict[str, Any]:
    from vb.agents.evaluation import load_set, score
    from vb.core.config import get_settings
    from vb.core.db import session_maker
    from vb.llm import repository as llm_calls
    from vb.llm.service import provider_from_settings

    with session_maker()() as session, job_context(session, "evaluate_reviewer", echo=True) as ctx:
        report = score(ctx, provider_from_settings(get_settings()), load_set())
        print("\n" + report.summary())
        calls = llm_calls.calls_for_job(session, ctx.job_id)
        return {
            "command": "eval",
            "summary": report.summary(),
            "results": [vars(r) for r in report.results],
            "calls": call_totals(calls),
        }


def run_lecture(file: Path, exam: str) -> dict[str, Any]:
    from fastapi.testclient import TestClient

    from vb.agents.progress import subject_for
    from vb.core.config import get_settings
    from vb.core.db import session_maker
    from vb.core.jobs import repository as jobs
    from vb.core.jobs.handlers import HANDLERS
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
            segment_id = uuid.UUID(segment["id"])
            job = jobs.job_for_subject(session, subject_for(segment_id))
            assert job is not None
            log = [(line.agent, line.kind, line.message) for line in jobs.logs_for(session, job.id)]
            items = items_for_segment(session, segment_id)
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
