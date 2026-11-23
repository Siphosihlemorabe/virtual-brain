"""F1: before the first capture, the learner sees what is captured and accepts; the acceptance is stored with its
timestamp and the notice's version. Capture is refused until then."""

from fastapi.testclient import TestClient

from vb.accounts.consent import NOTICE_VERSION


def test_f1_the_notice_says_what_is_captured_and_where_it_goes(client: TestClient) -> None:
    body = client.get("/v1/consent").json()
    assert (body["accepted"], body["accepted_at"], body["notice_version"]) == (False, None, NOTICE_VERSION)
    text = body["notice"].lower()
    for point in ("tab", "audio", "deleted", "transcript", "personal study"):
        assert point in text  # what is captured, what is kept, what is deleted, and what it's for


def test_f1_accepting_stores_the_version_and_time(client: TestClient) -> None:
    response = client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})
    assert response.status_code == 201
    body = client.get("/v1/consent").json()
    assert body["accepted"] is True and body["accepted_at"] is not None


def test_f1_accepting_an_old_or_unknown_notice_is_refused(client: TestClient) -> None:
    response = client.post("/v1/consent", json={"notice_version": "capture-1999-01"})
    assert response.status_code == 409
    assert client.get("/v1/consent").json()["accepted"] is False
