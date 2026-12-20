"""F3 through the API: a captured stretch of tab audio is uploaded, stored only until transcribed, and followed."""

import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.api.conftest import SavingSwitch
from vb.accounts.consent import NOTICE_VERSION
from vb.accounts.repository import create_learner
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses

AUDIO = b"\x1aE\xdf\xa3fake-webm-bytes"  # the content doesn't matter here: the transcriber is faked in job tests


@pytest.fixture(autouse=True)
def capture_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr("vb.capture.api.capture_dir", lambda: tmp_path)
    return tmp_path


def consent(client: TestClient) -> None:
    client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})


def new_lecture(client: TestClient) -> str:
    course = client.post("/v1/courses", json={"name": "AWS"}).json()
    response = client.post(f"/v1/courses/{course['id']}/lectures", json={"title": "Live: EC2"})
    assert response.status_code == 201
    assert response.json()["source"] == "capture" and response.json()["segment_count"] == 0
    return str(response.json()["id"])


def upload(
    client: TestClient, lecture_id: str, start_s: float = 0.0, data: bytes = AUDIO, kind: str = "audio/webm"
) -> Any:
    return client.post(
        f"/v1/lectures/{lecture_id}/captures",
        data={"start_s": str(start_s)},
        files={"audio": ("part.webm", data, kind)},
    )


def test_f1_capture_is_refused_before_consent(client: TestClient) -> None:
    lecture_id = new_lecture(client)
    response = upload(client, lecture_id)
    assert response.status_code == 403 and "notice" in response.json()["detail"].lower()


def test_f3_an_upload_is_stored_temporarily_and_queued_for_transcription(
    client: TestClient, session: Session, capture_dir: Path
) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    response = upload(client, lecture_id, start_s=300.0)
    assert response.status_code == 202
    capture = response.json()
    assert capture["status"] == "queued"

    job = jobs.get_job(session, uuid.UUID(capture["id"]))
    assert job is not None and job.kind == "transcribe_capture"
    assert (job.payload["lecture_id"], job.payload["start_s"]) == (lecture_id, 300.0)
    stored = Path(job.payload["path"])
    assert stored.parent == capture_dir and stored.read_bytes() == AUDIO  # kept only until the job is done


def test_f3_if_the_upload_cant_be_saved_its_audio_is_deleted(
    real_session_client: TestClient, saving: SavingSwitch, capture_dir: Path
) -> None:
    # Found by the manual checklist (27 Nov): the API answered 202 while the save failed, and the audio stayed
    # on disk with no job to transcribe or delete it.
    consent(real_session_client)
    lecture_id = new_lecture(real_session_client)
    saving.fail()
    assert upload(real_session_client, lecture_id).status_code == 500
    assert list(capture_dir.iterdir()) == []


def test_f3_the_capture_can_be_followed(client: TestClient) -> None:
    consent(client)
    capture = upload(client, new_lecture(client)).json()
    body = client.get(f"/v1/captures/{capture['id']}").json()
    assert (body["status"], body["error"]) == ("queued", None)


def test_f3_only_audio_is_accepted(client: TestClient) -> None:
    consent(client)
    response = upload(client, new_lecture(client), data=b"<html>", kind="text/html")
    assert response.status_code == 422


def test_f3_a_capture_that_is_too_large_is_refused(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("vb.capture.api.MAX_CAPTURE_BYTES", 10)
    consent(client)
    assert upload(client, new_lecture(client)).status_code == 413


def test_f3_another_learners_lecture_or_capture_is_not_found(client: TestClient, session: Session) -> None:
    consent(client)
    other = create_learner(session)
    course = courses.create_course(session, other.id, "Theirs", None, None)
    lecture = courses.create_lecture(session, course.id, "Theirs", "capture", [])
    assert upload(client, str(lecture.id)).status_code == 404
    theirs = jobs.enqueue(session, "transcribe_capture", {"lecture_id": str(lecture.id), "path": "x", "start_s": 0})
    assert client.get(f"/v1/captures/{theirs.id}").status_code == 404


def test_f3_a_capture_says_whether_speech_was_heard_once_transcribed(client: TestClient, session: Session) -> None:
    consent(client)
    capture = upload(client, new_lecture(client)).json()
    assert client.get(f"/v1/captures/{capture['id']}").json()["speech_found"] is None  # not transcribed yet

    jobs.set_result(session, uuid.UUID(capture["id"]), {"speech_found": False})
    jobs.finish(session, uuid.UUID(capture["id"]))
    body = client.get(f"/v1/captures/{capture['id']}").json()
    assert (body["status"], body["speech_found"]) == ("done", False)


def test_f26_a_lectures_captures_are_listed_with_what_became_of_them(client: TestClient, session: Session) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    later = upload(client, lecture_id, start_s=300.0).json()
    first = upload(client, lecture_id, start_s=0.0).json()
    jobs.set_result(session, uuid.UUID(first["id"]), {"speech_found": True, "segment_id": str(uuid.uuid4())})
    jobs.finish(session, uuid.UUID(first["id"]))

    listed = client.get(f"/v1/lectures/{lecture_id}/captures").json()
    assert [(c["start_s"], c["status"]) for c in listed] == [(0.0, "done"), (300.0, "queued")]  # lecture order
    assert listed[0]["speech_found"] is True and listed[0]["segment_id"] is not None
    assert listed[1]["segment_id"] is None and later["id"] == listed[1]["id"]
