"""#3569: following places, leaders and topics stores rows on Postgres, and follow_daily_count holds no identities.

Runs the real social_follows migrations (085, 093, 099, then 118, with and without 117) on a fresh database inside the
throwaway cluster (``follows_test``; the shared seed database is not touched), with synthetic ``jurisdictions`` and
``person_government`` rows, then calls the route functions with a real SQLAlchemy session.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from fastapi import HTTPException, Response
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.routes import follows

pytestmark = pytest.mark.db

MIGRATIONS = (
    Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
)
DB_NAME = "follows_test"
PLACE = "test_place_al"
LEADER = "ocd-person/test-0001"


def _migration(prefix: str) -> str:
    found = sorted(MIGRATIONS.glob(f"{prefix}_*.sql"))
    assert len(found) == 1, (
        f"expected one migration {prefix}_*.sql, found {[p.name for p in found]}"
    )
    return found[0].read_text(encoding="utf-8")


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


async def _fetch(dsn: str, sql: str) -> list[dict]:
    conn = await asyncpg.connect(dsn)
    try:
        return [dict(r) for r in await conn.fetch(sql)]
    finally:
        await conn.close()


# Only the columns the migrations and the routes read. Synthetic rows.
BASE = """
CREATE TABLE "user" (user_id SERIAL PRIMARY KEY, username TEXT);
CREATE TABLE tag (
    tag_id TEXT PRIMARY KEY, label TEXT, description TEXT, category TEXT, breadcrumb TEXT, icon TEXT,
    source_code TEXT, vocabulary TEXT
);
CREATE TABLE jurisdictions (jurisdiction_id TEXT, name TEXT, display_name TEXT, state_code TEXT);
CREATE TABLE person_government (person_id TEXT, full_name TEXT, state_code TEXT, jurisdiction_id TEXT);
INSERT INTO "user" (username) VALUES ('test-user-1'), ('test-user-2');
INSERT INTO jurisdictions VALUES ('test_place_al', 'Testville', 'Testville, AL', 'AL');
INSERT INTO person_government VALUES ('ocd-person/test-0001', 'Pat T.', 'AL', 'test_place_al');
"""


@pytest.fixture()
def follows_db(seeded_db):
    """A new database with 085, 093 and 099 applied (117 deliberately not, as on the local API DB on 2026-12-14)."""
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {DB_NAME}",
            f"CREATE DATABASE {DB_NAME}",
        )
    )
    dsn = _dsn_for(seeded_db, DB_NAME)
    asyncio.run(
        _run(dsn, BASE, _migration("085"), _migration("093"), _migration("099"))
    )
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


@pytest.fixture()
def session(follows_db):
    query = dict(p.split("=", 1) for p in urlsplit(follows_db).query.split("&"))
    engine = create_engine(
        f"postgresql+psycopg2://postgres@/{DB_NAME}",
        connect_args={"host": query["host"], "port": query["port"]},
    )
    db = sessionmaker(bind=engine)()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _follow(db, user_id: int, target_type: str, target_id: str):
    body = follows.FollowRequest(target_type=target_type, target_id=target_id)
    try:
        return asyncio.run(
            follows.follow(
                body, Response(), current_user=SimpleNamespace(user_id=user_id), db=db
            )
        )
    except HTTPException as exc:
        db.rollback()
        return exc


def _check_def(dsn: str) -> str:
    rows = asyncio.run(
        _fetch(
            dsn,
            "SELECT pg_get_constraintdef(oid) AS def FROM pg_constraint "
            "WHERE conrelid = 'public.social_follows'::regclass AND contype = 'c'",
        )
    )
    assert len(rows) == 1, rows
    return rows[0]["def"]


def test_before_118_a_place_follow_is_rejected(follows_db, session):
    answer = _follow(session, 1, "place", PLACE)
    assert isinstance(answer, HTTPException) and answer.status_code == 500


def test_after_118_place_leader_and_topic_follows_are_stored(follows_db, session):
    asyncio.run(_run(follows_db, _migration("118")))
    check = _check_def(follows_db)
    for allowed in (
        "user",
        "official",
        "organization",
        "tag",
        "place",
        "leader",
        "topic",
    ):
        assert f"'{allowed}'" in check
    assert "'cause'" not in check

    for target_type, target_id in (
        ("place", PLACE),
        ("leader", LEADER),
        ("topic", "data-centers"),
    ):
        answer = _follow(session, 1, target_type, target_id)
        assert not isinstance(answer, HTTPException), answer
        assert answer.created is True and answer.follower_count == 1

    again = _follow(session, 1, "place", PLACE)
    assert again.created is False and again.follower_count == 1
    other = _follow(session, 2, "place", PLACE)
    assert other.created is True and other.follower_count == 2

    rows = asyncio.run(
        _fetch(
            follows_db, "SELECT target_type, target_uid FROM social_follows ORDER BY id"
        )
    )
    assert [(r["target_type"], r["target_uid"]) for r in rows] == [
        ("place", PLACE),
        ("leader", LEADER),
        ("topic", "data-centers"),
        ("place", PLACE),
    ]


def test_unknown_targets_are_404_against_the_real_marts(follows_db, session):
    asyncio.run(_run(follows_db, _migration("118")))
    for target_type in ("place", "leader", "topic"):
        answer = _follow(session, 1, target_type, "not-a-real-id")
        assert isinstance(answer, HTTPException) and answer.status_code == 404


def test_list_names_each_target(follows_db, session):
    asyncio.run(_run(follows_db, _migration("118")))
    _follow(session, 1, "place", PLACE)
    _follow(session, 1, "leader", LEADER)
    listed = asyncio.run(
        follows.list_follows(
            Response(),
            target_type=None,
            target_id=None,
            current_user=SimpleNamespace(user_id=1),
            db=session,
        )
    )
    labels = {(i.target_type, i.target_id): i.label for i in listed.follows}
    assert labels == {("place", PLACE): "Testville, AL", ("leader", LEADER): "Pat T."}


def test_the_daily_count_view_has_no_identities(follows_db, session):
    asyncio.run(_run(follows_db, _migration("118")))
    _follow(session, 1, "place", PLACE)
    _follow(session, 2, "place", PLACE)
    _follow(session, 1, "leader", LEADER)
    cols = asyncio.run(
        _fetch(
            follows_db,
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'follow_daily_count' "
            "ORDER BY ordinal_position",
        )
    )
    assert [c["column_name"] for c in cols] == ["target_type", "follow_date", "follows"]
    rows = asyncio.run(
        _fetch(
            follows_db,
            "SELECT target_type, follows FROM follow_daily_count ORDER BY target_type",
        )
    )
    assert rows == [
        {"target_type": "leader", "follows": 1},
        {"target_type": "place", "follows": 2},
    ]


def test_118_runs_twice_and_after_117(follows_db):
    asyncio.run(
        _run(follows_db, _migration("117"), _migration("118"), _migration("118"))
    )
    assert "'place'" in _check_def(follows_db)


def test_118_keeps_cause_while_cause_rows_remain(follows_db):
    asyncio.run(
        _run(
            follows_db,
            "INSERT INTO social_follows (follower_id, target_type, target_id) VALUES (1, 'cause', 7)",
            _migration("118"),
        )
    )
    check = _check_def(follows_db)
    assert "'place'" in check and "'cause'" in check
