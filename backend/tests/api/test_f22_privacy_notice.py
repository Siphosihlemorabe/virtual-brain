"""F22: one plain-language privacy notice says what is captured, where it is stored, who sees it, how long each kind
of data is kept and how to delete it. It is accepted before first use, recorded with its version; a new version
must be accepted again."""

from fastapi.testclient import TestClient

from vb.accounts.consent import NOTICE_VERSION


def notice(client: TestClient) -> str:
    text: str = client.get("/v1/consent").json()["notice"]
    return text.lower()


def test_f22_it_says_where_the_data_is_stored(client: TestClient) -> None:
    text = notice(client)
    assert "where it is stored" in text
    assert "your own computer" in text  # true today: the server runs locally
    assert "stockholm" in text and "eu-north-1" in text  # where it would go online, and that the notice changes first


def test_f22_it_says_who_sees_it_including_the_ai_company(client: TestClient) -> None:
    text = notice(client)
    assert "who sees it" in text and "only you" in text
    # Transcripts, screenshots and notes are sent to the language model: say who that is, and where.
    assert "anthropic" in text and "united states" in text
    assert "never sold" in text


def test_f22_it_says_how_long_each_kind_is_kept(client: TestClient) -> None:
    text = notice(client)
    assert "how long it is kept" in text
    assert "until you delete" in text  # transcripts, questions, answers, notes, screenshots
    assert "audio" in text and "deleted" in text  # once transcribed
    assert "never record or keep the video" in text


def test_f22_it_says_how_to_delete_it(client: TestClient) -> None:
    text = notice(client)
    assert "how to delete it" in text and "delete all my data" in text


def test_f22_it_is_a_new_version_that_must_be_accepted_again(client: TestClient) -> None:
    body = client.get("/v1/consent").json()
    assert body["notice_version"] not in ("capture-2026-11", "capture-2026-12", "capture-2026-12b")
    assert body["accepted"] is False
    assert client.post("/v1/consent", json={"notice_version": "capture-2026-12b"}).status_code == 409
    accepted = client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})
    assert accepted.status_code == 201
    assert client.get("/v1/consent").json()["accepted"] is True
