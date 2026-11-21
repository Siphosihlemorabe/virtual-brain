"""F24 and F18 through the API: courses, exam outlines, importing transcripts, and who may see what."""

import io
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from vb.accounts.repository import create_learner
from vb.core.jobs.models import JobRecord
from vb.courses import repository, skeletons

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "transcripts"


@pytest.fixture(autouse=True)
def exam_outlines(session: Session) -> None:
    for data in skeletons.load_all():
        repository.ensure_exam_skeleton(session, data)


def make_course(client: TestClient, exam_code: str | None = "CLF-C02") -> str:
    response = client.post(
        "/v1/courses", json={"name": "AWS Cloud Practitioner", "platform": "DataCamp", "exam_code": exam_code}
    )
    assert response.status_code == 201
    return str(response.json()["id"])


def upload(client: TestClient, course_id: str, filename: str, data: bytes, permission: bool = True) -> Any:
    return client.post(
        f"/v1/courses/{course_id}/lectures/upload",
        data={"title": filename, "permission_confirmed": str(permission).lower()},
        files={"file": (filename, data)},
    )


# ---------------------------------------------------------------- courses and exam outlines (F18)


def test_f18_exams_lists_clf_c02_with_its_domains(client: TestClient) -> None:
    [exam] = [e for e in client.get("/v1/exams").json() if e["code"] == "CLF-C02"]
    assert [d["code"] for d in exam["domains"]] == ["1", "2", "3", "4"]


def test_f18_a_course_can_follow_an_exam_or_run_in_dynamic_mode(client: TestClient) -> None:
    make_course(client, "CLF-C02")
    make_course(client, None)
    assert [c["exam_code"] for c in client.get("/v1/courses").json()] == ["CLF-C02", None]  # None = "less certain"


def test_f18_an_unknown_exam_is_refused(client: TestClient) -> None:
    response = client.post("/v1/courses", json={"name": "x", "exam_code": "NOPE-01"})
    assert response.status_code == 422


# ---------------------------------------------------------------- importing (F24)


def test_f24_pasted_text_becomes_a_lecture_with_segments(client: TestClient) -> None:
    course_id = make_course(client)
    text = (SAMPLES / "ec2_notes.txt").read_text(encoding="utf-8")
    response = client.post(
        f"/v1/courses/{course_id}/lectures/paste",
        json={"title": "EC2 basics", "text": text, "permission_confirmed": True},
    )
    assert response.status_code == 201
    lecture = response.json()
    assert (lecture["source"], lecture["segment_count"]) == ("text", 1)

    [segment] = client.get(f"/v1/lectures/{lecture['id']}/segments").json()
    assert segment["lines"][0] == {
        "start": None,
        "end": None,
        "text": "Amazon EC2 gives you virtual servers in the cloud.",
    }


def test_f24_pasted_vtt_is_recognised_and_keeps_its_timestamps(client: TestClient) -> None:
    course_id = make_course(client)
    text = (SAMPLES / "shared_responsibility.vtt").read_text(encoding="utf-8")
    lecture = client.post(
        f"/v1/courses/{course_id}/lectures/paste",
        json={"title": "Shared responsibility", "text": text, "permission_confirmed": True},
    ).json()
    assert lecture["source"] == "vtt"
    [segment] = client.get(f"/v1/lectures/{lecture['id']}/segments").json()
    assert (segment["start_s"], segment["end_s"]) == (0.0, 75.25)


@pytest.mark.parametrize("filename", ["s3_basics.srt", "shared_responsibility.vtt", "ec2_notes.txt"])
def test_f24_uploaded_files_are_imported(client: TestClient, filename: str) -> None:
    response = upload(client, make_course(client), filename, (SAMPLES / filename).read_bytes())
    assert response.status_code == 201


def test_f24_an_uploaded_docx_is_imported(client: TestClient) -> None:
    document = Document()
    document.add_paragraph("AWS Lambda runs code without servers. You pay per request.")
    buffer = io.BytesIO()
    document.save(buffer)
    response = upload(client, make_course(client), "lambda.docx", buffer.getvalue())
    assert response.status_code == 201
    assert response.json()["source"] == "docx"


def test_f24_the_learner_must_confirm_permission(client: TestClient) -> None:
    course_id = make_course(client)
    pasted = client.post(
        f"/v1/courses/{course_id}/lectures/paste", json={"title": "x", "text": "Hello.", "permission_confirmed": False}
    )
    uploaded = upload(client, course_id, "ec2_notes.txt", b"Hello.", permission=False)
    assert pasted.status_code == 422 and "permission" in pasted.json()["detail"]
    assert uploaded.status_code == 422
    assert client.get(f"/v1/courses/{course_id}/lectures").json() == []  # nothing was stored


def test_f24_bad_files_get_a_clear_message(client: TestClient) -> None:
    course_id = make_course(client)
    pdf = upload(client, course_id, "slides.pdf", b"%PDF-1.7")
    empty = upload(client, course_id, "empty.vtt", b"WEBVTT\n\n")
    too_big = upload(client, course_id, "huge.txt", b"word. " * 400_000)  # about 2.4 MB
    assert pdf.status_code == 422 and ".vtt" in pdf.json()["detail"]
    assert empty.status_code == 422 and "No transcript text" in empty.json()["detail"]
    assert too_big.status_code == 413


# ---------------------------------------------------------------- privacy: one learner never sees another's courses


def test_f24_another_learners_course_is_not_found(client: TestClient, session: Session) -> None:
    other = create_learner(session, email="someone-else@example.com")
    their_course = repository.create_course(session, other.id, "Their course", None, None)
    assert client.get(f"/v1/courses/{their_course.id}/lectures").status_code == 404
    paste = client.post(
        f"/v1/courses/{their_course.id}/lectures/paste",
        json={"title": "x", "text": "Hi.", "permission_confirmed": True},
    )
    assert paste.status_code == 404


# ---------------------------------------------------------------- after import: questions are prepared (F4-F6)


def test_f24_an_import_queues_one_question_job_per_segment(client: TestClient, session: Session) -> None:
    course_id = make_course(client)
    words = " ".join(f"Sentence number {n} about Amazon S3 storage." for n in range(250))  # ~1,750 words
    lecture = client.post(
        f"/v1/courses/{course_id}/lectures/paste",
        json={"title": "S3", "text": words, "permission_confirmed": True},
    ).json()
    segments = client.get(f"/v1/lectures/{lecture['id']}/segments").json()
    assert len(segments) == lecture["segment_count"] > 1

    queued = session.scalars(select(JobRecord).where(JobRecord.kind == "process_segment")).all()
    assert sorted(job.payload["segment_id"] for job in queued) == sorted(s["id"] for s in segments)
    assert {job.status for job in queued} == {"queued"}
