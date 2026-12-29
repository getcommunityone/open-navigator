"""#3569: following places, leaders and topics stores rows on Postgres, and follow_daily_count holds no identities.

Runs the real social_follows migrations (085, 093, 099, then 118, with and without 117) on a fresh database inside the
throwaway cluster (``follows_test``; the shared seed database is not touched), with synthetic ``jurisdictions`` and
``person_government`` rows, then calls the route functions with a real SQLAlchemy session.

Since #3577 a place follow turns its weekly email on (``social_follows.notify``, migration 120), so the routes need
120: ``_ready`` applies 118 and 120. A follow made before 120 stays off.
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
CREATE TABLE jurisdictions (jurisdiction_id TEXT, name TEXT, display_name TEXT, state_code TEXT, jurisdiction_type TEXT);
CREATE TABLE person_government (person_id TEXT, full_name TEXT, state_code TEXT, jurisdiction_id TEXT);
INSERT INTO "user" (username) VALUES ('test-user-1'), ('test-user-2');
INSERT INTO jurisdictions VALUES ('test_place_al', 'Testville', 'Testville, AL', 'AL', 'town');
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


def _ready(dsn: str) -> None:
    """118 (the follow targets) and 120 (notify, which the routes read and write since #3577)."""
    asyncio.run(_run(dsn, _migration("118"), _migration("120")))


def _check_def(dsn: str) -> str:
    rows = asyncio.run(
        _fetch(
            dsn,
            "SELECT pg_get_constraintdef(oid) AS def FROM pg_constraint "
            "WHERE conrelid = 'public.social_follows'::regclass AND contype = 'c'",
        )
    )
    # 120 adds ck_social_follows_notify_target; the target-type CHECK is the one naming the types.
    rows = [r for r in rows if "target_type" in r["def"] and "notify" not in r["def"]]
    assert len(rows) == 1, rows
    return rows[0]["def"]


def test_before_118_a_place_follow_is_rejected(follows_db, session):
    answer = _follow(session, 1, "place", PLACE)
    assert isinstance(answer, HTTPException) and answer.status_code == 500


def test_after_118_place_leader_and_topic_follows_are_stored(follows_db, session):
    _ready(follows_db)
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
    _ready(follows_db)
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
    assert {i.target_type: i.place_type for i in listed.follows} == {
        "place": "town",
        "leader": None,
    }


def test_the_daily_count_view_has_no_identities(follows_db, session):
    _ready(follows_db)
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


def test_a_new_place_follow_turns_its_weekly_email_on(follows_db, session):
    """#3577: on by default for a new place follow; #3578: a new topic follow turns its alerts on; never a leader."""
    _ready(follows_db)
    place = _follow(session, 1, "place", PLACE)
    leader = _follow(session, 1, "leader", LEADER)
    topic = _follow(session, 1, "topic", "data-centers")
    assert place.weekly_email is True and place.topic_alerts is False
    assert leader.weekly_email is False and leader.topic_alerts is False
    assert topic.weekly_email is False and topic.topic_alerts is True
    rows = asyncio.run(
        _fetch(
            follows_db,
            "SELECT target_type, notify, notify_changed_at IS NOT NULL AS stamped FROM social_follows ORDER BY id",
        )
    )
    assert [(r["target_type"], r["notify"], r["stamped"]) for r in rows] == [
        ("place", True, True),
        ("leader", False, False),
        ("topic", True, True),
    ]


def test_a_place_followed_before_120_stays_off(follows_db, session):
    """#3577 Decision 3: never backfilled, and following it again doesn't turn it on behind the reader's back."""
    asyncio.run(
        _run(
            follows_db,
            _migration("118"),
            "INSERT INTO social_follows (follower_id, target_type, target_uid) VALUES (1, 'place', 'test_place_al')",
            _migration("120"),
        )
    )
    again = _follow(session, 1, "place", PLACE)
    assert again.created is False and again.weekly_email is False
    listed = asyncio.run(
        follows.list_follows(
            Response(),
            target_type="place",
            target_id=None,
            current_user=SimpleNamespace(user_id=1),
            db=session,
        )
    )
    assert [(i.target_id, i.notify) for i in listed.follows] == [(PLACE, False)]


def _notify(db, user_id: int, target_type: str, target_uid: str, on: bool):
    body = follows.NotifyRequest(target_type=target_type, target_uid=target_uid, on=on)
    return asyncio.run(
        follows.set_notify(
            body, Response(), current_user=SimpleNamespace(user_id=user_id), db=db
        )
    )


def test_turning_the_weekly_email_off_and_on_on_postgres(follows_db, session):
    _ready(follows_db)
    _follow(session, 1, "place", PLACE)
    off = _notify(session, 1, "place", PLACE, False)
    off_again = _notify(session, 1, "place", PLACE, False)
    on = _notify(session, 1, "place", PLACE, True)
    missing = _notify(session, 2, "place", PLACE, True)
    assert (off.on, off.changed) == (False, True)
    assert off_again.changed is False
    assert (on.on, on.changed) == (True, True)
    assert missing.status_code == 404
    events = asyncio.run(
        _fetch(
            follows_db,
            "SELECT user_id, scope, target_uid, via FROM email_unsubscribe_event",
        )
    )
    # One stop recorded: the repeat changed nothing, and turning it on is not a stop.
    assert events == [
        {"user_id": 1, "scope": "place", "target_uid": PLACE, "via": "settings"}
    ]
    assert asyncio.run(_fetch(follows_db, "SELECT notify FROM social_follows")) == [
        {"notify": True}
    ]
