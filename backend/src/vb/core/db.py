"""Database connection and the base class every table inherits (docs/design/database.md).

Only repository.py files use this module directly (portability rule P2).
"""

import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy import DateTime, Dialect, Engine, MetaData, Uuid, create_engine, delete, event
from sqlalchemy.engine import Connection, CursorResult, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator

from vb.core.config import get_settings

# Predictable constraint names, identical on every database (needed to change constraints in migrations later).
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """A timestamp stored as UTC that always comes back with a time zone, on every database.

    PostgreSQL keeps the time zone; SQLite doesn't, and hands back "naive" times that Python refuses to compare with
    aware ones. This type makes every database behave the same (portability rule P12). Same column type in the
    database, so no migration is needed.
    """

    impl = DateTime(timezone=True)
    cache_ok = True  # safe for SQLAlchemy to cache queries that use this type

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        """Python → database."""
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime: use a time-zone-aware value such as utcnow()")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        """Database → Python. A value without a time zone was stored as UTC by process_bind_param."""
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class Entity(Base):
    """Columns every table has. Both values are set in Python, not by the database (rules P4, P5)."""

    __abstract__ = True

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


def delete_ids(session: Session, model: type[Entity], ids: Sequence[uuid.UUID]) -> int:
    """Deletes these rows of one table and says how many went. For repositories only (rule P2)."""
    if not ids:
        return 0
    result: CursorResult[Any] = session.execute(delete(model).where(model.id.in_(ids)))  # type: ignore[assignment]
    return result.rowcount


def create_db_engine(url: str) -> Engine:
    """Every engine in the app, tests and migrations is made here, so each database gets the same behaviour."""
    # pool_pre_ping checks a pooled connection still works before using it.
    engine = create_engine(url, pool_pre_ping=True)
    if make_url(url).get_backend_name() == "sqlite":
        _make_sqlite_behave(engine)
    return engine


def _make_sqlite_behave(engine: Engine) -> None:
    """SQLite needs two switches to match PostgreSQL (SQLAlchemy's documented recipe for the sqlite3 driver):
    foreign keys enforced, and transactions (including savepoints) controlled by SQLAlchemy, not the driver."""

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection: Any, connection_record: Any) -> None:
        dbapi_connection.isolation_level = None  # stop the driver starting transactions on its own
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")  # SQLite ignores foreign keys unless asked
        cursor.close()

    @event.listens_for(engine, "begin")
    def _on_begin(connection: Connection) -> None:
        connection.exec_driver_sql("BEGIN")


@lru_cache
def get_engine() -> Engine:
    return create_db_engine(get_settings().database_url)


@lru_cache
def session_maker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine())


@contextmanager
def unit_of_work(make_session: Callable[[], Session]) -> Iterator[Session]:
    """All changes inside are saved together if the block finishes, and all undone if anything fails."""
    session = make_session()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one unit of work per request. Endpoints ask for it through SessionDep."""
    with unit_of_work(session_maker()) as session:
        yield session


# Every endpoint and the login check use this one declaration. scope="function" saves the changes *before* the
# response is sent, so a failed save is an error (500), never a success; FastAPI's default saves after.
# One declaration also means one session per request: FastAPI shares a dependency only when its scope matches.
SessionDep = Annotated[Session, Depends(get_session, scope="function")]
