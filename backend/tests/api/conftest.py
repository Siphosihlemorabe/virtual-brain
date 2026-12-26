"""Fixtures shared by the API tests."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from vb.core.db import get_session
from vb.main import create_app


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """An API client whose requests use the test session, so nothing outlives the test."""
    app = create_app()

    def test_session() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(app) as test_client:
        yield test_client


class SavingSwitch:
    """Makes the next saves fail, the way a locked or lost database does. Counts sessions opened per request."""

    def __init__(self, session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
        self._session, self._monkeypatch, self.sessions_opened = session, monkeypatch, 0

    def fail(self) -> None:
        def commit() -> None:
            raise OperationalError("COMMIT", {}, Exception("database is locked"))

        self._monkeypatch.setattr(self._session, "commit", commit)


@pytest.fixture
def saving(session: Session, monkeypatch: pytest.MonkeyPatch) -> SavingSwitch:
    return SavingSwitch(session, monkeypatch)


@pytest.fixture
def real_session_client(
    session: Session, saving: SavingSwitch, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    """Like `client`, but through the real get_session (its commit included), on the test session.
    Server errors come back as 500 responses, as a browser would see them."""

    def make_session() -> Session:
        saving.sessions_opened += 1
        return session

    monkeypatch.setattr("vb.core.db.session_maker", lambda: make_session)
    with TestClient(create_app(), raise_server_exceptions=False) as test_client:
        yield test_client
