"""UTCDateTime: timestamps keep their time zone on every database, here proven on SQLite (which has none)."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import Column, Engine, Integer, MetaData, Table, insert, select
from sqlalchemy.exc import StatementError

from vb.core.db import UTCDateTime, create_db_engine

metadata = MetaData()
stamps = Table("stamps", metadata, Column("id", Integer, primary_key=True), Column("at", UTCDateTime))


@pytest.fixture
def sqlite() -> Iterator[Engine]:
    engine = create_db_engine("sqlite://")  # in memory
    metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_a_time_comes_back_in_utc_with_its_time_zone(sqlite: Engine) -> None:
    johannesburg = timezone(timedelta(hours=2))
    with sqlite.begin() as conn:
        conn.execute(insert(stamps).values(id=1, at=datetime(2026, 11, 21, 14, 0, tzinfo=johannesburg)))
        stored = conn.execute(select(stamps.c.at)).scalar_one()
    assert stored == datetime(2026, 11, 21, 12, 0, tzinfo=UTC)  # same moment, expressed in UTC
    assert stored.tzinfo is UTC


def test_comparing_times_works_after_storage(sqlite: Engine) -> None:
    with sqlite.begin() as conn:
        conn.execute(insert(stamps).values(id=1, at=datetime(2026, 11, 21, 12, 0, tzinfo=UTC)))
        later = conn.execute(select(stamps.c.id).where(stamps.c.at < datetime(2026, 11, 22, tzinfo=UTC))).all()
    assert later == [(1,)]


def test_a_time_without_a_time_zone_is_refused(sqlite: Engine) -> None:
    with pytest.raises(StatementError, match="naive datetime"), sqlite.begin() as conn:
        conn.execute(insert(stamps).values(id=1, at=datetime(2026, 11, 21, 12, 0)))
