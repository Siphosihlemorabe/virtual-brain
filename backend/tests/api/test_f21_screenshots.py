"""F21 through the API: screenshots of the captured tab are stored with their lecture and time, kept until the
learner deletes them, and only ever as images (never the video)."""

import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.api.conftest import SavingSwitch
from vb.accounts.consent import NOTICE_VERSION
from vb.accounts.repository import create_learner
from vb.capture import repository as screenshots
from vb.capture.images import FolderImageStore
from vb.core.jobs import repository as jobs
from vb.courses import repository as courses

# The smallest real images of each kind we accept: only the first bytes ("magic numbers") are checked.
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32


@pytest.fixture(autouse=True)
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FolderImageStore:
    folder_store = FolderImageStore(tmp_path)
    monkeypatch.setattr("vb.capture.api.image_store", lambda: folder_store)
    return folder_store


def consent(client: TestClient) -> None:
    client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})


def new_lecture(client: TestClient) -> str:
    course = client.post("/v1/courses", json={"name": "AWS"}).json()
    return str(client.post(f"/v1/courses/{course['id']}/lectures", json={"title": "Live: EC2"}).json()["id"])


def upload(
    client: TestClient,
    lecture_id: str,
    at_s: float = 12.5,
    data: bytes = PNG,
    kind: str = "image/png",
    trigger: str = "auto",
) -> Any:
    return client.post(
        f"/v1/lectures/{lecture_id}/screenshots",
        data={"at_s": str(at_s), "trigger": trigger},
        files={"image": ("shot", data, kind)},
    )


def stored_files(store: FolderImageStore) -> list[Path]:
    return list(store.root.iterdir())


def test_f1_screenshots_are_refused_before_consent(client: TestClient) -> None:
    response = upload(client, new_lecture(client))
    assert response.status_code == 403 and "notice" in response.json()["detail"].lower()


def test_f21_a_screenshot_is_kept_with_its_lecture_and_time(client: TestClient) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    response = upload(client, lecture_id, at_s=42.0, trigger="manual")
    assert response.status_code == 201
    shot = response.json()
    assert (shot["lecture_id"], shot["at_s"], shot["trigger"]) == (lecture_id, 42.0, "manual")

    assert [s["id"] for s in client.get(f"/v1/lectures/{lecture_id}/screenshots").json()] == [shot["id"]]
    image = client.get(f"/v1/screenshots/{shot['id']}/image")
    assert image.status_code == 200
    assert (image.content, image.headers["content-type"]) == (PNG, "image/png")


def test_f21_a_lectures_screenshots_come_in_time_order(client: TestClient) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    for at_s in (300.0, 5.0, 61.0):
        upload(client, lecture_id, at_s=at_s)
    listed = client.get(f"/v1/lectures/{lecture_id}/screenshots").json()
    assert [s["at_s"] for s in listed] == [5.0, 61.0, 300.0]


@pytest.mark.parametrize(("data", "kind"), [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")])
def test_f21_png_jpeg_and_webp_are_accepted(client: TestClient, data: bytes, kind: str) -> None:
    consent(client)
    assert upload(client, new_lecture(client), data=data, kind=kind).status_code == 201


@pytest.mark.parametrize(
    ("data", "kind"),
    [
        (b"\x1aE\xdf\xa3webm", "video/webm"),  # the video itself is never kept
        (b"<html>", "text/html"),
        (b"<html>", "image/png"),  # says it's an image, but isn't one
    ],
)
def test_f21_only_images_are_kept_never_video(
    client: TestClient, store: FolderImageStore, data: bytes, kind: str
) -> None:
    consent(client)
    assert upload(client, new_lecture(client), data=data, kind=kind).status_code == 422
    assert stored_files(store) == []


def test_f21_a_screenshot_that_is_too_large_is_refused(
    client: TestClient, store: FolderImageStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("vb.capture.api.MAX_SCREENSHOT_BYTES", 10)
    consent(client)
    assert upload(client, new_lecture(client)).status_code == 413
    assert stored_files(store) == []


def test_f21_deleting_a_screenshot_removes_it_and_its_image(client: TestClient, store: FolderImageStore) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    shot = upload(client, lecture_id).json()
    assert len(stored_files(store)) == 1

    assert client.delete(f"/v1/screenshots/{shot['id']}").status_code == 204
    assert client.get(f"/v1/lectures/{lecture_id}/screenshots").json() == []
    assert client.get(f"/v1/screenshots/{shot['id']}/image").status_code == 404
    assert stored_files(store) == []


def test_f21_if_the_upload_cant_be_saved_its_image_is_deleted(
    real_session_client: TestClient, saving: SavingSwitch, store: FolderImageStore
) -> None:
    # The same lesson as audio (27 Nov): a failed save must not leave a file behind that nothing points to.
    consent(real_session_client)
    lecture_id = new_lecture(real_session_client)
    saving.fail()
    assert upload(real_session_client, lecture_id).status_code == 500
    assert stored_files(store) == []


def test_f21_another_learners_screenshots_are_not_found(
    client: TestClient, session: Session, store: FolderImageStore
) -> None:
    consent(client)
    other = create_learner(session)
    course = courses.create_course(session, other.id, "Theirs", None, None)
    lecture = courses.create_lecture(session, course.id, "Theirs", "capture", [])
    theirs = screenshots.add_screenshot(session, lecture.id, 1.0, "auto", "image/png", store.put(PNG, "image/png"))

    assert upload(client, str(lecture.id)).status_code == 404
    assert client.get(f"/v1/lectures/{lecture.id}/screenshots").status_code == 404
    assert client.get(f"/v1/screenshots/{theirs.id}/image").status_code == 404
    assert client.delete(f"/v1/screenshots/{theirs.id}").status_code == 404
    assert client.get(f"/v1/screenshots/{uuid.uuid4()}/image").status_code == 404


def test_f25_each_kept_screenshot_is_queued_to_be_read(client: TestClient, session: Session) -> None:
    consent(client)
    shot = upload(client, new_lecture(client)).json()
    job = jobs.job_for_subject(session, f"screenshot:{shot['id']}")
    assert job is not None and (job.kind, job.payload) == ("read_screenshot", {"screenshot_id": shot["id"]})


def test_f25_what_a_screenshot_showed_can_be_read_back(client: TestClient) -> None:
    consent(client)
    shot = upload(client, new_lecture(client)).json()
    body = client.get(f"/v1/screenshots/{shot['id']}/reading").json()
    # Not read yet; and course-quiz answers stay off until detection is measured (F25), so nothing is asked.
    assert body == {"kind": None, "course_quiz": None, "ask_learner": False}


def test_f25_a_screenshot_can_be_labelled_by_hand(client: TestClient, session: Session) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    shot = upload(client, lecture_id).json()
    response = client.put(f"/v1/screenshots/{shot['id']}/hand-label", json={"kind": "quiz"})
    assert response.status_code == 200 and response.json()["hand_kind"] == "quiz"
    [listed] = client.get(f"/v1/lectures/{lecture_id}/screenshots").json()
    assert (listed["kind"], listed["hand_kind"]) == (None, "quiz")  # not read yet; labelled by hand
    assert client.put(f"/v1/screenshots/{shot['id']}/hand-label", json={"kind": "cat"}).status_code == 422


def test_f25_the_labellers_accuracy_is_measured_against_the_hand_labels(client: TestClient, session: Session) -> None:
    consent(client)
    lecture_id = new_lecture(client)
    # (what the screen reader saw, what the learner says it really is)
    pairs = [
        ("quiz", "quiz"),
        ("quiz", "quiz"),
        ("video", "quiz"),
        ("quiz", "video"),
        ("video", "video"),
        (None, "other"),
    ]
    for seen, really in pairs:
        shot = upload(client, lecture_id).json()
        if seen:
            screenshots.set_kind(session, uuid.UUID(shot["id"]), seen)
        client.put(f"/v1/screenshots/{shot['id']}/hand-label", json={"kind": really})

    body = client.get("/v1/quality/screen-labels").json()
    assert (body["hand_labelled"], body["compared"], body["agreed"]) == (6, 5, 3)  # one wasn't read yet
    assert body["accuracy"] == 0.6
    assert (body["quizzes_found"], body["quizzes_missed"], body["false_quizzes"]) == (2, 1, 1)
    assert body["measured"] is False  # needs 50 compared screenshots (spec F25)
