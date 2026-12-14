"""A request answers only after its changes are saved, so a failed save is an error, never a success.

Found by the manual checklist (27 Nov): POST /v1/consent answered 201 "accepted", then its commit failed with
"database is locked" and nothing was stored.
"""

from fastapi.testclient import TestClient

from tests.api.conftest import SavingSwitch
from vb.accounts.consent import NOTICE_VERSION


def test_a_request_whose_save_fails_answers_with_an_error(
    real_session_client: TestClient, saving: SavingSwitch
) -> None:
    saving.fail()
    response = real_session_client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})
    assert response.status_code == 500


def test_a_request_that_saves_is_stored_when_it_answers(real_session_client: TestClient) -> None:
    assert real_session_client.post("/v1/consent", json={"notice_version": NOTICE_VERSION}).status_code == 201
    assert real_session_client.get("/v1/consent").json()["accepted"] is True


def test_one_request_is_one_unit_of_work(real_session_client: TestClient, saving: SavingSwitch) -> None:
    # The login check and the endpoint must share one session, or their changes are saved separately.
    real_session_client.post("/v1/consent", json={"notice_version": NOTICE_VERSION})
    assert saving.sessions_opened == 1
