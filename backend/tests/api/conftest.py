"""Fixtures shared by the API tests."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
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
