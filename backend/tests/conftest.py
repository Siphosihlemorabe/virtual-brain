"""Shared test fixtures: a fresh test database per run, and a rolled-back transaction per test.

The database comes from VB_DATABASE_URL: PostgreSQL by default, or SQLite (portability rule P12), e.g.
    VB_DATABASE_URL=sqlite:///unused.sqlite uv run pytest
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from vb.core.config import get_settings
from vb.core.db import create_db_engine

BACKEND = Path(__file__).resolve().parents[1]
TEST_DB = "vb_test"


def fresh_test_database(tmp_path_factory: pytest.TempPathFactory) -> URL:
    """An empty test database on the configured kind of server; returns its URL."""
    url = make_url(get_settings().database_url)
    if url.get_backend_name() == "sqlite":
        database_file = (tmp_path_factory.mktemp("db") / "vb_test.sqlite").as_posix()  # a new file per run
        return make_url(f"sqlite:///{database_file}")
    url = url.set(database=TEST_DB)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin.dispose()
    return url


@pytest.fixture(scope="session")
def engine(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Engine]:
    """Create the test database once per test run and apply every migration to it."""
    url = fresh_test_database(tmp_path_factory).render_as_string(hide_password=False)

    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    # Alembic's config treats % as special, so double it (URLs can contain %, e.g. in a password).
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")

    test_engine = create_db_engine(url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session inside a transaction that is rolled back after the test, so tests never affect each other."""
    with engine.connect() as conn:
        transaction = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as s:
            yield s
        transaction.rollback()
