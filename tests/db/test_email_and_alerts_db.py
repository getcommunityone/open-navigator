"""#3576: migration 120 on Postgres: keys, CHECKs, the no-identity view, unsubscribe, and the account-deletion cascade.

Runs the real social_follows migrations (085, 093, 099, 118) and then 120 on a fresh database inside the throwaway
cluster (``email_test``; the shared seed database is not touched), with synthetic users and follows. No email is sent.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from core_lib.email import UnsubscribeClaim
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.models import (
    AlertMatch,
    EmailSend,
    EmailUnsubscribeEvent,
    SocialFollow,
    UserEmailPref,
)
from api.routes import unsubscribe

pytestmark = pytest.mark.db

MIGRATIONS = (
    Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
)
DB_NAME = "email_test"
NEW_TABLES = ("user_email_pref", "email_send", "alert_match", "email_unsubscribe_event")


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


def _rows(dsn: str, sql: str) -> list[dict]:
    return asyncio.run(_fetch(dsn, sql))


# Only the columns the migrations read. Synthetic rows; user 1 follows a place and a topic from before 120.
BASE = """
CREATE TABLE "user" (user_id SERIAL PRIMARY KEY, username TEXT);
CREATE TABLE tag (
    tag_id TEXT PRIMARY KEY, label TEXT, description TEXT, category TEXT, breadcrumb TEXT, icon TEXT,
    source_code TEXT, vocabulary TEXT
);
INSERT INTO "user" (username) VALUES ('test-user-1'), ('test-user-2');
"""
OLD_FOLLOWS = """
INSERT INTO social_follows (follower_id, target_type, target_uid, created_at) VALUES
    (1, 'place', 'test_place_al', '2026-12-01 10:00'),
    (1, 'topic', 'data-centers', '2026-12-01 10:00'),
    (1, 'leader', 'ocd-person/test-0001', '2026-12-01 10:00'),
    (2, 'place', 'test_place_al', '2026-12-02 10:00');
"""


@pytest.fixture()
def email_db(seeded_db):
    """A new database with the follows migrations, pre-120 follows, then 120 and 121 (#3577: email_send.attempts)."""
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {DB_NAME}",
            f"CREATE DATABASE {DB_NAME}",
        )
    )
    dsn = _dsn_for(seeded_db, DB_NAME)
    asyncio.run(
        _run(
            dsn,
            BASE,
            _migration("085"),
            _migration("093"),
            _migration("099"),
            _migration("118"),
            OLD_FOLLOWS,
            _migration("120"),
            _migration("121"),
            _migration("122"),
            # alert_match.text_send_id (#3783), which the AlertMatch model maps.
            _migration("124"),
            # alert_match.read_at (#4295), the same.
            _migration("132"),
        )
    )
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


@pytest.fixture()
def session(email_db):
    query = dict(p.split("=", 1) for p in urlsplit(email_db).query.split("&"))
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


async def _rejected(dsn: str, sql: str) -> bool:
    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute(sql)
    except (
        asyncpg.CheckViolationError,
        asyncpg.UniqueViolationError,
        asyncpg.ForeignKeyViolationError,
    ):
        return True
    finally:
        await conn.close()
    return False


def test_120_runs_twice_and_follows_from_before_it_stay_off(email_db):
    asyncio.run(_run(email_db, _migration("120"), _migration("121")))
    rows = _rows(
        email_db,
        "SELECT target_type, notify, notify_changed_at FROM social_follows ORDER BY id",
    )
    assert [r["notify"] for r in rows] == [False, False, False, False]
    assert all(r["notify_changed_at"] is None for r in rows)
    tables = _rows(
        email_db,
        "SELECT c.relname, (SELECT count(*) FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype = 'p') AS pks "
        "FROM pg_class c WHERE c.relname = ANY(ARRAY['user_email_pref','email_send','alert_match',"
        "'email_unsubscribe_event']) AND c.relkind = 'r' ORDER BY c.relname",
    )
    assert [(t["relname"], t["pks"]) for t in tables] == sorted(
        (t, 1) for t in NEW_TABLES
    )


def test_the_foreign_keys_cascade_or_set_null(email_db):
    fks = _rows(
        email_db,
        "SELECT conrelid::regclass::text AS tbl, confrelid::regclass::text AS ref, confdeltype::text AS on_delete "
        "FROM pg_constraint WHERE contype = 'f' AND conrelid::regclass::text = ANY(ARRAY['user_email_pref',"
        "'email_send','alert_match','email_unsubscribe_event']) ORDER BY 1, 2",
    )
    assert [(f["tbl"], f["ref"], f["on_delete"]) for f in fks] == [
        ("alert_match", '"user"', "c"),
        ("alert_match", "email_send", "n"),
        ("alert_match", "text_send", "n"),  # migration 124 (#3783)
        ("email_send", '"user"', "c"),
        ("email_unsubscribe_event", '"user"', "c"),
        ("user_email_pref", '"user"', "c"),
    ]


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE social_follows SET notify = true WHERE target_type = 'leader'",
        "INSERT INTO user_email_pref (user_id, alert_frequency) VALUES (1, 'hourly')",
        "INSERT INTO email_send (user_id, kind, period_key, status) VALUES (1, 'monthly', '2026-12-14', 'sent')",
        "INSERT INTO email_send (user_id, kind, period_key, status) VALUES (1, 'weekly', '2026-12-14', 'bounced')",
        "INSERT INTO email_unsubscribe_event (user_id, scope, target_uid, via) VALUES (1, 'leader', 'x', 'link')",
        "INSERT INTO email_unsubscribe_event (user_id, scope, target_uid, via) VALUES (1, 'all', NULL, 'carrier')",
        "INSERT INTO email_unsubscribe_event (user_id, scope, target_uid, via) VALUES (1, 'all', 'x', 'link')",
        "INSERT INTO email_unsubscribe_event (user_id, scope, target_uid, via) VALUES (1, 'place', NULL, 'link')",
        "INSERT INTO email_send (user_id, kind, period_key, status) VALUES (99, 'weekly', '2026-12-14', 'sent')",
        "INSERT INTO email_send (user_id, kind, period_key, status, attempts) VALUES (1, 'weekly', '2026-12-14', 'failed', 0)",
    ],
)
def test_checks_and_foreign_keys_reject_bad_rows(email_db, sql):
    assert asyncio.run(_rejected(email_db, sql)), sql


def test_one_send_per_reader_kind_and_period_and_one_match_per_item(email_db):
    asyncio.run(
        _run(
            email_db,
            "INSERT INTO email_send (user_id, kind, period_key, status) VALUES (1, 'weekly', '2026-12-14', 'sent')",
            "INSERT INTO alert_match (user_id, topic_slug, topic_upcoming_id, jurisdiction_id) "
            "VALUES (1, 'data-centers', 'tu-1', 'test_place_al')",
        )
    )
    assert asyncio.run(
        _rejected(
            email_db,
            "INSERT INTO email_send (user_id, kind, period_key, status) VALUES (1, 'weekly', '2026-12-14', 'failed')",
        )
    )
    assert asyncio.run(
        _rejected(
            email_db,
            "INSERT INTO alert_match (user_id, topic_slug, topic_upcoming_id, jurisdiction_id) "
            "VALUES (1, 'data-centers', 'tu-1', 'test_place_al')",
        )
    )


def test_the_daily_count_view_has_no_identities(email_db):
    asyncio.run(
        _run(
            email_db,
            "UPDATE social_follows SET notify = true, notify_changed_at = '2026-12-14 12:00+00' "
            "WHERE target_type IN ('place', 'topic')",
        )
    )
    cols = _rows(
        email_db,
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'email_subscription_daily_count' "
        "ORDER BY ordinal_position",
    )
    assert [c["column_name"] for c in cols] == ["kind", "on_date", "readers"]
    rows = _rows(
        email_db,
        "SELECT kind, on_date, readers FROM email_subscription_daily_count ORDER BY kind",
    )
    assert rows == [
        {"kind": "topic_alert", "on_date": date(2026, 12, 14), "readers": 1},
        {"kind": "weekly_email", "on_date": date(2026, 12, 14), "readers": 2},
    ]
    asyncio.run(
        _run(
            email_db,
            "INSERT INTO user_email_pref (user_id, all_off_at) VALUES (2, now())",
        )
    )
    rows = _rows(
        email_db,
        "SELECT kind, readers FROM email_subscription_daily_count ORDER BY kind",
    )
    assert rows == [
        {"kind": "topic_alert", "readers": 1},
        {"kind": "weekly_email", "readers": 1},
    ]


def test_unsubscribe_stops_and_records_on_postgres(email_db, session):
    asyncio.run(
        _run(
            email_db,
            "UPDATE social_follows SET notify = true WHERE target_type IN ('place', 'topic')",
        )
    )
    place = UnsubscribeClaim(user_id=1, scope="place", target="test_place_al")
    assert unsubscribe._stop(session, place, "one_click") is True
    assert unsubscribe._stop(session, place, "one_click") is False
    assert (
        unsubscribe._stop(
            session, UnsubscribeClaim(user_id=1, scope="all", target=None), "link"
        )
        is True
    )
    rows = _rows(
        email_db,
        "SELECT follower_id, target_type, notify, notify_changed_at IS NOT NULL AS changed FROM social_follows "
        "WHERE target_type IN ('place', 'topic') ORDER BY id",
    )
    assert [
        (r["follower_id"], r["target_type"], r["notify"], r["changed"]) for r in rows
    ] == [
        (1, "place", False, True),
        (1, "topic", True, False),
        (2, "place", True, False),
    ]
    events = _rows(
        email_db,
        "SELECT user_id, scope, target_uid, via FROM email_unsubscribe_event ORDER BY 1, 2",
    )
    assert events == [
        {"user_id": 1, "scope": "all", "target_uid": None, "via": "link"},
        {
            "user_id": 1,
            "scope": "place",
            "target_uid": "test_place_al",
            "via": "one_click",
        },
    ]
    assert _rows(
        email_db,
        "SELECT all_off_at IS NOT NULL AS off FROM user_email_pref WHERE user_id = 1",
    ) == [{"off": True}]


def test_the_orm_models_read_the_migrated_tables(email_db, session):
    for model in (UserEmailPref, EmailSend, AlertMatch, EmailUnsubscribeEvent):
        assert session.query(model).all() == []
    session.add(
        EmailSend(
            user_id=1, kind="weekly", period_key=date(2026, 12, 14), status="sent"
        )
    )
    session.commit()
    send = session.query(EmailSend).one()
    session.add(
        AlertMatch(
            user_id=1,
            topic_slug="data-centers",
            topic_upcoming_id="tu-1",
            jurisdiction_id="test_place_al",
            email_send_id=send.email_send_id,
        )
    )
    session.commit()
    assert (
        session.query(SocialFollow.notify)
        .filter_by(follower_id=1, target_type="place")
        .scalar()
        is False
    )


def test_deleting_the_account_deletes_every_email_row(email_db):
    asyncio.run(
        _run(
            email_db,
            "UPDATE social_follows SET notify = true WHERE target_type IN ('place', 'topic')",
            "INSERT INTO user_email_pref (user_id) VALUES (1), (2)",
            "INSERT INTO email_send (user_id, kind, period_key, status) VALUES "
            "(1, 'weekly', '2026-12-14', 'sent'), (2, 'weekly', '2026-12-14', 'sent')",
            "INSERT INTO alert_match (user_id, topic_slug, topic_upcoming_id, jurisdiction_id, email_send_id) "
            "SELECT user_id, 'data-centers', 'tu-' || user_id, 'test_place_al', email_send_id FROM email_send",
            "INSERT INTO email_unsubscribe_event (user_id, scope, target_uid, via) VALUES "
            "(1, 'place', 'test_place_al', 'link'), (2, 'all', NULL, 'one_click')",
            'DELETE FROM "user" WHERE user_id = 1',
        )
    )
    for table, key in (
        ("social_follows", "follower_id"),
        ("user_email_pref", "user_id"),
        ("email_send", "user_id"),
        ("alert_match", "user_id"),
        ("email_unsubscribe_event", "user_id"),
    ):
        owners = {
            r["owner"] for r in _rows(email_db, f"SELECT {key} AS owner FROM {table}")
        }
        assert owners == {2}, table

    # A send row that goes leaves its matches in place, unlinked.
    asyncio.run(_run(email_db, "DELETE FROM email_send WHERE user_id = 2"))
    assert _rows(email_db, "SELECT email_send_id FROM alert_match") == [
        {"email_send_id": None}
    ]
