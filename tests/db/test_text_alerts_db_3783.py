"""#3783: the text alert job on Postgres (``core_lib.notify.text_alerts``).

Two fresh databases inside the throwaway cluster (the shared seed database is not touched): an API database with the
real migrations (follows 085, 093, 099, 118; email and alerts 120, 121; phone and texts 122, 124) and synthetic readers
with the reserved 555-01xx numbers; and a serving database with synthetic ``jurisdictions``, ``topic_upcoming`` and
``civicsearch_topic`` rows. Every text goes to the fake transport; nothing touches the network.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from core_lib.notify import text_alerts
from core_lib.sms import FakeTransport, TextSettings
from loguru import logger

pytestmark = pytest.mark.db

MIGRATIONS = (
    Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
)
API_DB = "text_alerts_api_test"
SERVING_DB = "text_alerts_serving_test"
# 16:00 UTC is 10:00 in Alabama (Central): inside the window. In Texas (zone unknown) it is 8:00 on the Pacific side.
MORNING = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)
NEXT_MORNING = datetime(2026, 12, 15, 16, 0, tzinfo=UTC)
EARLY = datetime(2026, 12, 14, 13, 0, tzinfo=UTC)  # 7:00 in Alabama
LATE = datetime(2026, 12, 15, 2, 30, tzinfo=UTC)  # 20:30 on Dec 14 in Alabama
SETTINGS = TextSettings(transport="fake", monthly_limit=10)


def _phone(n: int) -> str:
    return f"+1205555010{n}"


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


def _rows(dsn: str, sql: str) -> list[tuple]:
    async def go() -> list[tuple]:
        conn = await asyncpg.connect(dsn)
        try:
            return [tuple(r.values()) for r in await conn.fetch(sql)]
        finally:
            await conn.close()

    return asyncio.run(go())


# Synthetic readers.
# 1: confirmed number; follows place A (Alabama) and data-centers with alerts on.
# 2: number given but not confirmed; the same follows.
# 3: no number; the same follows.
# 4: confirmed; follows place T (Texas, zone unknown) and data-centers.
# 5: confirmed; follows place A and data-centers; today's text already sent.
# 6: confirmed; follows place A and data-centers; stopped all email (texts are separate).
# 7: confirmed; follows place A and data-centers with alerts off.
API = """
CREATE TABLE "user" (
    user_id SERIAL PRIMARY KEY, username TEXT, email TEXT NOT NULL, is_verified BOOLEAN, is_active BOOLEAN
);
CREATE TABLE tag (
    tag_id TEXT PRIMARY KEY, label TEXT, description TEXT, category TEXT, breadcrumb TEXT, icon TEXT,
    source_code TEXT, vocabulary TEXT
);
INSERT INTO "user" (username, email, is_verified, is_active)
SELECT 'test-user-' || n, 'reader-' || n || '@example.test', true, true FROM generate_series(1, 7) AS n;
"""
FOLLOWS = f"""
INSERT INTO social_follows (follower_id, target_type, target_uid, notify, notify_changed_at) VALUES
    (1, 'place', 'test_place_a', true, now()), (1, 'topic', 'data-centers', true, now()),
    (2, 'place', 'test_place_a', true, now()), (2, 'topic', 'data-centers', true, now()),
    (3, 'place', 'test_place_a', true, now()), (3, 'topic', 'data-centers', true, now()),
    (4, 'place', 'test_place_t', true, now()), (4, 'topic', 'data-centers', true, now()),
    (5, 'place', 'test_place_a', true, now()), (5, 'topic', 'data-centers', true, now()),
    (6, 'place', 'test_place_a', true, now()), (6, 'topic', 'data-centers', true, now()),
    (7, 'place', 'test_place_a', true, now()), (7, 'topic', 'data-centers', false, now());
INSERT INTO user_email_pref (user_id, all_off_at) VALUES (6, now());
INSERT INTO user_phone (user_id, phone_e164, consent_at, consent_version, confirmed_at) VALUES
    (1, '{_phone(1)}', now(), '2027-01', now()),
    (2, '{_phone(2)}', now(), '2027-01', NULL),
    (4, '{_phone(4)}', now(), '2027-01', now()),
    (5, '{_phone(5)}', now(), '2027-01', now()),
    (6, '{_phone(6)}', now(), '2027-01', now()),
    (7, '{_phone(7)}', now(), '2027-01', now());
INSERT INTO text_send (user_id, period_key, status, segments) VALUES (5, '2026-12-14', 'sent', 1);
"""

SERVING = """
CREATE TABLE jurisdictions (jurisdiction_id TEXT, name TEXT, display_name TEXT, state_name TEXT);
CREATE TABLE civicsearch_topic (topic_id INT PRIMARY KEY, name TEXT, query_id TEXT, source TEXT);
CREATE TABLE topic_upcoming (
    topic_upcoming_id TEXT PRIMARY KEY, topic_id INT NOT NULL, topic_slug TEXT NOT NULL, kind TEXT NOT NULL,
    match_basis TEXT NOT NULL, item_date DATE NOT NULL, item_time TEXT, jurisdiction_id TEXT, jurisdiction_name TEXT,
    state_code TEXT NOT NULL, body_name TEXT, title TEXT, source_url TEXT NOT NULL, source_label TEXT NOT NULL,
    matched_text TEXT NOT NULL, tentative BOOLEAN NOT NULL DEFAULT false
);
INSERT INTO jurisdictions VALUES
    ('test_place_a', 'Testville', 'Testville', 'Alabama'),
    ('test_place_t', 'Texton', 'Texton', 'Texas');
INSERT INTO civicsearch_topic VALUES (100001, 'Data centers', 'data-centers', 'curated');
INSERT INTO topic_upcoming VALUES
    ('u-agenda', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-16', '6:00 PM', 'test_place_a',
     NULL, 'AL', 'Test City Council', 'Regular meeting', 'https://agenda.example.test/1', 'Agenda',
     'AGENDA PASSAGE', false),
    ('u-notice', 100001, 'data-centers', 'hearing', 'official_notice', '2026-12-18', NULL, 'test_place_a',
     'Testville', 'AL', NULL, 'Public hearing on the test rezoning', 'https://notice.example.test/1',
     'Official notice', 'NOTICE PASSAGE', true),
    ('u-guess', 100001, 'data-centers', 'meeting', 'place_discussed_before', '2026-12-15', NULL, 'test_place_a',
     'Testville', 'AL', NULL, 'GUESSED MEETING', 'https://agenda.example.test/guess', 'Meeting page',
     'TRANSCRIPT PASSAGE', false),
    ('u-past', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-10', NULL, 'test_place_a',
     NULL, 'AL', NULL, 'PAST MEETING', 'https://agenda.example.test/past', 'Agenda', 'PAST PASSAGE', false),
    ('u-texas', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-16', NULL, 'test_place_t',
     NULL, 'TX', NULL, 'Texas meeting', 'https://agenda.example.test/tx', 'Agenda', 'TX PASSAGE', false);
"""


@pytest.fixture()
def dbs(seeded_db):
    """(api_dsn, serving_dsn): two new databases, dropped afterwards."""
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {API_DB}",
            f"CREATE DATABASE {API_DB}",
            f"DROP DATABASE IF EXISTS {SERVING_DB}",
            f"CREATE DATABASE {SERVING_DB}",
        )
    )
    api, serving = _dsn_for(seeded_db, API_DB), _dsn_for(seeded_db, SERVING_DB)
    asyncio.run(
        _run(
            api,
            API,
            *(
                _migration(p)
                for p in ("085", "093", "099", "118", "120", "121", "122", "124")
            ),
            FOLLOWS,
        )
    )
    asyncio.run(_run(serving, SERVING))
    try:
        yield api, serving
    finally:
        asyncio.run(
            _run(
                seeded_db,
                f"DROP DATABASE IF EXISTS {API_DB} WITH (FORCE)",
                f"DROP DATABASE IF EXISTS {SERVING_DB} WITH (FORCE)",
            )
        )


@pytest.fixture()
def caplog(caplog):
    handler_id = logger.add(caplog.handler, format="{message}", level="DEBUG")
    yield caplog
    logger.remove(handler_id)


def _texts(
    dbs, now: datetime = MORNING, *, settings: TextSettings = SETTINGS, **kwargs
) -> text_alerts.TextRunCounts:
    async def go():
        api = await asyncpg.connect(dbs[0])
        serving = await asyncpg.connect(dbs[1])
        try:
            return await text_alerts.run(
                api,
                serving,
                now=now,
                settings=settings,
                sleep=lambda _s: None,
                **kwargs,
            )
        finally:
            await api.close()
            await serving.close()

    return asyncio.run(go())


def _sends(api_dsn: str) -> list[tuple]:
    return _rows(
        api_dsn,
        "SELECT user_id, period_key, status, segments FROM text_send ORDER BY user_id, period_key",
    )


def _texted(api_dsn: str) -> list[tuple]:
    return _rows(
        api_dsn,
        "SELECT m.user_id, m.topic_upcoming_id, s.period_key FROM alert_match m "
        "JOIN text_send s ON s.text_send_id = m.text_send_id ORDER BY 1, 2",
    )


def _by_to(fake: FakeTransport) -> dict[str, str]:
    return {t.to: t.body for t in fake.sent}


def test_a_dry_run_counts_and_sends_or_writes_nothing(dbs):
    fake = FakeTransport()
    counts = _texts(dbs, transport=fake)
    # Readers with a confirmed number and alerts on: 1, 4, 5, 6 (2 isn't confirmed, 3 has no number, 7 has alerts off).
    assert counts.matches.readers == 4
    assert counts.readers == 4
    # 1 and 6 would get a text; 5 already had today's; 4's Texas place is outside the window on the Pacific side.
    assert (counts.to_send, counts.left_out, counts.already, counts.outside_hours) == (
        2,
        0,
        1,
        1,
    )
    assert counts.segments == 2
    assert fake.sent == []
    assert _rows(dbs[0], "SELECT count(*) FROM alert_match") == [(0,)]
    assert _sends(dbs[0]) == [(5, date(2026, 12, 14), "sent", 1)]


def test_only_confirmed_readers_get_one_confirmed_item_with_its_link(dbs):
    fake = FakeTransport()
    counts = _texts(dbs, send_mode=True, transport=fake)
    assert (counts.sent, counts.failed) == (2, 0)
    bodies = _by_to(fake)
    assert sorted(bodies) == [
        _phone(1),
        _phone(6),
    ]  # never 2 (unconfirmed), 3 (no number), 7 (alerts off)
    body = bodies[_phone(1)]
    assert body == (
        "CommunityOne Navigator, Data centers: Regular meeting, Testville, AL, Dec 16 6:00 PM. "
        "https://agenda.example.test/1 +1 more. Reply STOP to end"
    )
    assert all(t.segments == 1 for t in fake.sent)
    for guess in ("GUESSED", "PAST", "PASSAGE"):
        assert guess not in " ".join(bodies.values())
    assert _texted(dbs[0]) == [
        (1, "u-agenda", date(2026, 12, 14)),
        (6, "u-agenda", date(2026, 12, 14)),
    ]
    assert (1, date(2026, 12, 14), "sent", 1) in _sends(dbs[0])


def test_one_text_a_day_and_the_next_item_the_next_day(dbs):
    fake = FakeTransport()
    _texts(dbs, send_mode=True, transport=fake, only_user=1)
    again = _texts(dbs, send_mode=True, transport=fake, only_user=1)
    assert (again.sent, again.already) == (0, 1)
    assert len(fake.sent) == 1
    _texts(dbs, NEXT_MORNING, send_mode=True, transport=fake, only_user=1)
    assert len(fake.sent) == 2
    assert (
        "https://notice.example.test/1" in fake.sent[1].body
        and "more" not in fake.sent[1].body
    )
    assert _texted(dbs[0]) == [
        (1, "u-agenda", date(2026, 12, 14)),
        (1, "u-notice", date(2026, 12, 15)),
    ]


@pytest.mark.parametrize("now", [EARLY, LATE])
def test_nothing_goes_out_before_nine_or_after_eight_where_the_place_is(dbs, now):
    fake = FakeTransport()
    counts = _texts(dbs, now, send_mode=True, transport=fake)
    assert counts.sent == 0 and fake.sent == []
    assert counts.outside_hours == 4
    assert _sends(dbs[0]) == [(5, date(2026, 12, 14), "sent", 1)]


def test_an_unknown_zone_waits_for_the_hours_every_mainland_zone_shares(dbs):
    fake = FakeTransport()
    # 19:00 UTC: 13:00 Central, 11:00 Pacific. Texas is split across zones, so it goes only now.
    counts = _texts(
        dbs,
        datetime(2026, 12, 14, 19, 0, tzinfo=UTC),
        send_mode=True,
        transport=fake,
        only_user=4,
    )
    assert counts.sent == 1
    assert "https://agenda.example.test/tx" in fake.sent[0].body


def test_the_monthly_limit_stops_the_job_and_counts_who_was_left_out(dbs, caplog):
    fake = FakeTransport()
    # Reader 5's text this month counts: a limit of 2 leaves room for one.
    counts = _texts(
        dbs,
        send_mode=True,
        transport=fake,
        settings=TextSettings(transport="fake", monthly_limit=2),
    )
    assert (counts.sent_this_month, counts.sent, counts.left_out) == (1, 1, 1)
    assert [t.to for t in fake.sent] == [_phone(1)]
    assert "1 left out by the monthly limit" in counts.summary(MORNING, dry_run=False)
    assert "1 readers left out" in caplog.text


def test_an_unset_limit_sends_nothing(dbs):
    fake = FakeTransport()
    counts = _texts(
        dbs, send_mode=True, transport=fake, settings=TextSettings(transport="fake")
    )
    assert (counts.sent, counts.left_out) == (0, 2)
    assert fake.sent == []
    assert "TEXT_MONTHLY_LIMIT unset" in counts.summary(MORNING, dry_run=False)


def test_a_failed_text_is_kept_for_the_next_day(dbs):
    fake = FakeTransport()
    fake.fail_with = OSError("network down")
    counts = _texts(dbs, send_mode=True, transport=fake, only_user=1)
    assert (counts.sent, counts.failed) == (0, 1)
    assert (1, date(2026, 12, 14), "failed", 1) in _sends(dbs[0])
    assert _texted(dbs[0]) == []
    fake.fail_with = None
    assert (
        _texts(dbs, send_mode=True, transport=fake, only_user=1).already == 1
    )  # not retried the same day
    assert (
        _texts(dbs, NEXT_MORNING, send_mode=True, transport=fake, only_user=1).sent == 1
    )
    assert "https://agenda.example.test/1" in fake.sent[0].body


def test_no_number_or_body_in_the_logs(dbs, caplog):
    fake = FakeTransport()
    counts = _texts(dbs, send_mode=True, transport=fake)
    logger.info(counts.summary(MORNING, dry_run=False))
    assert fake.sent
    logged = caplog.text
    assert "text alerts" in logged
    for t in fake.sent:
        assert t.to not in logged and t.to[2:] not in logged
        assert t.body not in logged
    for fragment in (
        "5550101",
        "Regular meeting",
        "example.test",
        "Testville",
        "data-centers",
    ):
        assert fragment not in logged
