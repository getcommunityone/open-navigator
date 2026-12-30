"""#3577: the weekly place paper email job on Postgres (core_lib.notify.weekly_email).

Two fresh databases inside the throwaway cluster (the shared seed database is not touched): an API database with the
real follows migrations (085, 093, 099, 118), follows made before 120, then 120 and 121, and synthetic readers; and an
editions database with synthetic ``jurisdictions``, ``weekly_edition`` and ``weekly_edition_item`` rows. Every email
goes to the fake transport; nothing touches the network. Addresses are ``example.test``.
"""

from __future__ import annotations

import asyncio
import smtplib
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from core_lib.email import EmailSettings, FakeTransport
from core_lib.notify import weekly_email
from core_lib.notify.weekly_email import Pace, RunCounts
from loguru import logger

pytestmark = pytest.mark.db

MIGRATIONS = (
    Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
)
API_DB = "weekly_email_api_test"
EDITIONS_DB = "weekly_email_editions_test"
WEEK = date(2026, 12, 7)
TODAY = date(2026, 12, 14)
SECRET = "test-secret-" + "x" * 40
SETTINGS = EmailSettings(
    transport="fake",
    postal_address="1 Test Street, Testville, AL 00000",
    token_secret=SECRET,
    public_site_url="https://site.example.test",
)
FAST = Pace(per_minute=30, per_hour=100)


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


def _rows(dsn: str, sql: str) -> list[dict]:
    async def go() -> list[dict]:
        conn = await asyncpg.connect(dsn)
        try:
            return [dict(r) for r in await conn.fetch(sql)]
        finally:
            await conn.close()

    return asyncio.run(go())


# Synthetic readers. 1: three places on (news, quiet, no edition). 2: only a quiet place. 3: a place followed before
# 120 (off). 4: stopped all email. 5: sign-in not verified. 6: news, used by the only-user and pacing tests.
API_BASE = """
CREATE TABLE "user" (
    user_id SERIAL PRIMARY KEY, username TEXT, email TEXT NOT NULL, is_verified BOOLEAN, is_active BOOLEAN
);
CREATE TABLE tag (
    tag_id TEXT PRIMARY KEY, label TEXT, description TEXT, category TEXT, breadcrumb TEXT, icon TEXT,
    source_code TEXT, vocabulary TEXT
);
INSERT INTO "user" (username, email, is_verified, is_active) VALUES
    ('test-user-1', 'reader-1@example.test', true, true),
    ('test-user-2', 'reader-2@example.test', true, true),
    ('test-user-3', 'reader-3@example.test', true, true),
    ('test-user-4', 'reader-4@example.test', true, true),
    ('test-user-5', 'reader-5@example.test', false, true),
    ('test-user-6', 'reader-6@example.test', true, true);
"""
PRE_120_FOLLOWS = """
INSERT INTO social_follows (follower_id, target_type, target_uid) VALUES (3, 'place', 'test_place_a');
"""
NEW_FOLLOWS = """
INSERT INTO social_follows (follower_id, target_type, target_uid, notify, notify_changed_at) VALUES
    (1, 'place', 'test_place_a', true, now()),
    (1, 'place', 'test_place_quiet', true, now()),
    (1, 'place', 'test_place_none', true, now()),
    (2, 'place', 'test_place_quiet', true, now()),
    (4, 'place', 'test_place_a', true, now()),
    (5, 'place', 'test_place_a', true, now());
INSERT INTO social_follows (follower_id, target_type, target_uid, notify) VALUES (1, 'leader', 'ocd-person/test-1', false);
INSERT INTO user_email_pref (user_id, all_off_at) VALUES (4, now());
"""

EDITIONS = """
CREATE TABLE jurisdictions (
    jurisdiction_id TEXT, name TEXT, display_name TEXT, state_name TEXT, state_code TEXT, jurisdiction_type TEXT
);
CREATE TABLE event_decision (event_decision_id TEXT PRIMARY KEY, decision_statement TEXT);
CREATE TABLE event_decision_home (event_decision_id TEXT PRIMARY KEY, area_name TEXT, is_called_home BOOLEAN);
CREATE TABLE person_government (state_code TEXT, jurisdiction TEXT, full_name TEXT, office TEXT, is_current BOOLEAN);
CREATE TABLE weekly_edition (
    jurisdiction_id TEXT, week_start DATE, edition_kind TEXT, display_name TEXT, meeting_count INT, decision_count INT,
    is_quiet BOOLEAN, PRIMARY KEY (jurisdiction_id, week_start)
);
CREATE TABLE weekly_edition_item (
    weekly_edition_item_id TEXT PRIMARY KEY, jurisdiction_id TEXT, week_start DATE, section TEXT, rank_in_section INT,
    from_jurisdiction_id TEXT, title TEXT, summary TEXT, source_kind TEXT, source_id TEXT, source_url TEXT,
    start_seconds INT, occurred_on DATE, body_name TEXT, decision_count INT
);
INSERT INTO jurisdictions VALUES
    ('test_place_a', 'Testville', 'Testville', 'Alabama', 'AL'),
    ('test_place_quiet', 'Quietville', NULL, 'Alabama', 'AL'),
    ('test_place_none', 'Nowhereton', NULL, 'Alabama', 'AL');
INSERT INTO weekly_edition VALUES
    ('test_place_a', '2026-12-07', 'place', 'Testville, Alabama', 2, 4, false),
    ('test_place_quiet', '2026-12-07', 'place', 'Quietville, Alabama', 0, 0, true);
INSERT INTO weekly_edition_item VALUES
    ('d1', 'test_place_a', '2026-12-07', 'decisions', 1, 'test_place_a', 'Council approves the test budget',
     'MODEL SUMMARY ONE', 'decision', 'dec-1', 'https://video.example.test/watch?v=one', NULL, '2026-12-08'),
    ('d2', 'test_place_a', '2026-12-07', 'decisions', 2, 'test_place_a', 'Board names a test committee',
     'MODEL SUMMARY TWO', 'decision', 'dec-2', 'https://www.youtube.com/watch?v=two', 95, '2026-12-08'),
    ('d3', 'test_place_a', '2026-12-07', 'decisions', 3, 'test_place_a', 'Third test decision',
     NULL, 'decision', 'dec-3', 'https://video.example.test/3', NULL, '2026-12-09'),
    ('d4', 'test_place_a', '2026-12-07', 'decisions', 4, 'test_place_a', 'Fourth test decision is not shown',
     NULL, 'decision', 'dec-4', 'https://video.example.test/4', NULL, '2026-12-09'),
    ('d5', 'test_place_a', '2026-12-07', 'decisions', 5, 'test_place_a', 'A line with no web link',
     NULL, 'decision', 'dec-5', 'javascript:alert(1)', NULL, '2026-12-09'),
    ('m1', 'test_place_a', '2026-12-07', 'meetings', 1, 'test_place_a', 'Test City Council',
     NULL, 'meeting', 'mtg-1', 'https://video.example.test/meeting-1', NULL, '2026-12-08'),
    ('t1', 'test_place_a', '2026-12-07', 'topics', 1, 'test_place_a', 'Housing',
     'TRANSCRIPT PASSAGE Jane Resident said', 'topic', 'topic-1', 'https://video.example.test/topic', NULL, NULL),
    ('n1', 'test_place_a', '2026-12-07', 'next_week', 1, 'test_place_a', 'Public hearing on the test zoning',
     NULL, 'upcoming', 'up-1', 'https://agenda.example.test/1', NULL, '2026-12-16'),
    ('n2', 'test_place_a', '2026-12-07', 'next_week', 2, 'test_place_a', 'An item already past',
     NULL, 'upcoming', 'up-2', 'https://agenda.example.test/2', NULL, '2026-12-10');
"""


@pytest.fixture()
def dbs(seeded_db):
    """(api_dsn, editions_dsn): two new databases, dropped afterwards."""
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {API_DB}",
            f"CREATE DATABASE {API_DB}",
            f"DROP DATABASE IF EXISTS {EDITIONS_DB}",
            f"CREATE DATABASE {EDITIONS_DB}",
        )
    )
    api, editions = _dsn_for(seeded_db, API_DB), _dsn_for(seeded_db, EDITIONS_DB)
    asyncio.run(
        _run(
            api,
            API_BASE,
            _migration("085"),
            _migration("093"),
            _migration("099"),
            _migration("118"),
            PRE_120_FOLLOWS,
            _migration("120"),
            _migration("121"),
            NEW_FOLLOWS,
        )
    )
    asyncio.run(_run(editions, EDITIONS))
    try:
        yield api, editions
    finally:
        asyncio.run(
            _run(
                seeded_db,
                f"DROP DATABASE IF EXISTS {API_DB} WITH (FORCE)",
                f"DROP DATABASE IF EXISTS {EDITIONS_DB} WITH (FORCE)",
            )
        )


def _job(dbs, **kwargs) -> RunCounts:
    api_dsn, editions_dsn = dbs

    async def go() -> RunCounts:
        api = await asyncpg.connect(api_dsn)
        editions = await asyncpg.connect(editions_dsn)
        try:
            return await weekly_email.run(
                api,
                editions,
                week=WEEK,
                today=TODAY,
                settings=SETTINGS,
                pace=kwargs.pop("pace", FAST),
                sleep=kwargs.pop("sleep", lambda _s: None),
                **kwargs,
            )
        finally:
            await api.close()
            await editions.close()

    return asyncio.run(go())


def _sends(api_dsn: str) -> list[tuple]:
    return [
        (
            r["user_id"],
            r["kind"],
            r["period_key"],
            r["status"],
            r["attempts"],
            r["has_id"],
        )
        for r in _rows(
            api_dsn,
            "SELECT user_id, kind, period_key, status, attempts, provider_message_id IS NOT NULL AS has_id "
            "FROM email_send ORDER BY user_id",
        )
    ]


def _text(mime) -> str:
    return mime.get_body(("plain",)).get_content()


def _html(mime) -> str:
    return mime.get_body(("html",)).get_content()


@pytest.fixture()
def caplog(caplog):
    """loguru into caplog, so a test can read what the job logged."""
    handler_id = logger.add(caplog.handler, format="{message}", level="DEBUG")
    yield caplog
    logger.remove(handler_id)


def test_a_dry_run_counts_and_writes_nothing(dbs):
    fake = FakeTransport()
    counts = _job(dbs, transport=fake)
    # Readers 1 and 2 have it on; 3 (before 120), 4 (all off) and 5 (not verified) are not readers.
    assert counts.readers == 2
    assert (counts.to_send, counts.quiet, counts.already, counts.sent) == (1, 1, 0, 0)
    assert dict(counts.places_per_email) == {3: 1}
    assert fake.sent == []
    assert _sends(dbs[0]) == []


def test_one_email_covers_every_place_and_copies_only_served_lines(dbs):
    fake = FakeTransport()
    counts = _job(dbs, send_mode=True, transport=fake)
    assert (counts.sent, counts.failed, counts.quiet) == (1, 0, 1)
    assert [to for _from, to in fake.envelopes] == ["reader-1@example.test"]
    mime = fake.sent[0]
    assert (
        mime["Subject"]
        == "Our Town Weekly · Testville, Alabama and 2 more places · 7–13 December 2026"
    )
    text, body = _text(mime), _html(mime)
    # Headline: the top decision's title, word for word; up to 3 decisions, each linked.
    assert "Council approves the test budget" in text
    assert (
        "Board names a test committee" in text
        and "https://www.youtube.com/watch?v=two&t=95" in text
    )
    assert "Third test decision" in text
    assert "Fourth test decision is not shown" not in text
    assert "A line with no web link" not in text and "javascript:" not in body
    assert (
        "Test City Council" in text and "https://video.example.test/meeting-1" in text
    )
    # Coming up: only items not yet past.
    assert "Public hearing on the test zoning (16 December 2026)" in text
    assert "An item already past" not in text
    # No model text, no transcript passages, no topics.
    for absent in ("MODEL SUMMARY", "TRANSCRIPT PASSAGE", "Jane Resident", "Housing"):
        assert absent not in text and absent not in body
    # Quiet places get one line; a followed place with no edition that week is quiet too.
    assert "Quietville, Alabama: no meetings recorded this week." in text
    assert "Nowhereton, Alabama: no meetings recorded this week." in text
    assert "https://site.example.test/this-week/test_place_a/2026-12-07" in text
    # A stop link per place, stop-all, the reason and RFC 8058 headers (the footer from core_lib.email).
    for name in ("Testville, Alabama", "Quietville, Alabama", "Nowhereton, Alabama"):
        assert (
            f"Stop Our Town Weekly for {name}: https://site.example.test/unsubscribe?token="
            in text
        )
    assert "Stop all email from CommunityOne Navigator" in text
    assert "You follow 3 places on CommunityOne Navigator" in text
    assert mime["List-Unsubscribe"].startswith(
        "<https://site.example.test/api/unsubscribe?token="
    )
    assert mime["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "sent", 1, True)]


def test_no_email_when_every_place_is_quiet(dbs):
    fake = FakeTransport()
    counts = _job(dbs, send_mode=True, transport=fake, only_user=2)
    assert (counts.readers, counts.quiet, counts.sent) == (1, 1, 0)
    assert fake.sent == [] and _sends(dbs[0]) == []


def test_a_rerun_for_the_same_week_sends_nothing_new(dbs):
    fake = FakeTransport()
    _job(dbs, send_mode=True, transport=fake)
    again = _job(dbs, send_mode=True, transport=fake)
    dry = _job(dbs, transport=fake)
    assert (again.sent, again.already) == (0, 1)
    assert (dry.to_send, dry.already) == (0, 1)
    assert len(fake.sent) == 1
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "sent", 1, True)]


def _weeks(dbs) -> dict:
    async def go():
        editions = await asyncpg.connect(dbs[1])
        try:
            from core_lib.notify.editions import load_place_weeks

            return await load_place_weeks(
                editions, ["test_place_a", "test_place_quiet"], WEEK, today=TODAY
            )
        finally:
            await editions.close()

    return asyncio.run(go())


# Every name and address here is made up (#5551).
PRIVATE_LINES = """
UPDATE weekly_edition_item SET title = 'Patio permit for Dana Quillfeather at 4127 Elmwood deferred two weeks' WHERE source_id = 'dec-1';
UPDATE weekly_edition_item SET title = 'Rental license denied for Dana Quillfeather' WHERE source_id = 'dec-2';
UPDATE weekly_edition_item SET title = 'Alex Thistlewood named to the test committee' WHERE source_id = 'dec-3';
INSERT INTO event_decision VALUES
    ('dec-1', 'The board deferred the patio permit for the home at 4127 Elmwood Drive for two weeks.');
INSERT INTO event_decision_home VALUES ('dec-1', 'northeast Springfield near Main St and I-20', true);
INSERT INTO person_government VALUES ('AL', 'Testville', 'Alex Thistlewood', 'government', true);
"""


def test_the_email_gives_no_private_name_or_home_address(dbs):
    asyncio.run(_run(dbs[1], PRIVATE_LINES))
    week = _weeks(dbs)["test_place_a"]
    assert [d.title for d in week.decisions] == [
        "Patio permit for a person at a home in northeast Springfield near Main St and I-20 deferred two weeks",
        "Rental license denied for Dana Q.",
        "Alex Thistlewood named to the test committee",
    ]
    assert week.headline == "Patio permit for a person at a home in northeast Springfield near Main St and I-20 deferred two weeks"


def _send_one(dsn: str, user_id: int, weeks: dict, transport: FakeTransport):
    async def go():
        api = await asyncpg.connect(dsn)
        try:
            return await weekly_email._send_one(
                api,
                user_id,
                False,
                week=WEEK,
                weeks=weeks,
                site=SETTINGS.public_site_url,
                secret=SECRET,
                settings=SETTINGS,
                transport=transport,
            )
        finally:
            await api.close()

    return asyncio.run(go())


def test_without_a_claim_held_the_reader_gets_the_email(dbs):
    """The control for the parallel-claim test: with real editions and no claim, the same call sends."""
    fake = FakeTransport()
    assert _send_one(dbs[0], 1, _weeks(dbs), fake) == (True, 2)
    assert len(fake.sent) == 1


def test_the_unique_key_stops_a_parallel_claim(dbs):
    """Two runs at once: while one run holds its uncommitted claim, the other's insert waits on the unique key, then
    finds the row and sends nothing."""
    weeks = _weeks(dbs)
    second_fake = FakeTransport()

    async def go():
        a = await asyncpg.connect(dbs[0])
        b = await asyncpg.connect(dbs[0])
        try:
            holder = a.transaction()
            await holder.start()
            claimed = await a.fetchval(weekly_email.CLAIM_SQL, 1, "weekly", WEEK)
            assert claimed is not None
            second = asyncio.create_task(
                weekly_email._send_one(
                    b,
                    1,
                    False,
                    week=WEEK,
                    weeks=weeks,
                    site=SETTINGS.public_site_url,
                    secret=SECRET,
                    settings=SETTINGS,
                    transport=second_fake,
                )
            )
            await asyncio.sleep(0.5)
            assert not second.done()  # waiting on the first run's claim
            await a.execute(weekly_email.RECORD_SQL, claimed, "sent", "<test-id>")
            await holder.commit()
            return await asyncio.wait_for(second, 10)
        finally:
            await a.close()
            await b.close()

    assert asyncio.run(go()) is None
    assert second_fake.sent == []
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "sent", 1, True)]


def test_a_malformed_address_is_stored_as_failed_and_not_logged(dbs, caplog):
    asyncio.run(
        _run(dbs[0], """UPDATE "user" SET email = 'not an address' WHERE user_id = 1""")
    )
    fake = FakeTransport()
    counts = _job(dbs, send_mode=True, transport=fake)
    assert (counts.sent, counts.failed) == (0, 1)
    assert fake.sent == []
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "failed", 1, False)]
    assert "refused" in caplog.text and "not an address" not in caplog.text
    assert "Run again with --week 2026-12-07" in counts.summary(WEEK, dry_run=False)


def test_an_account_gone_during_the_run_is_skipped_with_no_id_logged(dbs, caplog):
    """An account deleted after the run loaded its readers fails the claim's foreign key (simulated with an id that
    has no account): rolled back, skipped, only the error's class name logged."""
    fake = FakeTransport()
    assert _send_one(dbs[0], 987654, _weeks(dbs), fake) is None
    assert fake.sent == [] and _sends(dbs[0]) == []
    assert "ForeignKeyViolationError" in caplog.text
    assert "987654" not in caplog.text and "user_id" not in caplog.text


def test_a_failed_send_is_stored_without_an_address_and_retried_once(dbs):
    fake = FakeTransport()
    fake.fail_with = smtplib.SMTPServerDisconnected(
        "connection to the test server dropped"
    )
    first = _job(dbs, send_mode=True, transport=fake)
    assert (first.sent, first.failed) == (0, 1)
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "failed", 1, False)]
    stored = _rows(dbs[0], "SELECT * FROM email_send")[0]
    assert not any("@" in str(v) for v in stored.values())

    retry = _job(dbs, send_mode=True, transport=fake)
    assert (retry.failed, retry.retried) == (1, 1)
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "failed", 2, False)]

    fake.fail_with = None
    third = _job(dbs, send_mode=True, transport=fake)
    assert (third.sent, third.failed, third.already) == (0, 0, 1)
    assert fake.sent == []


def test_a_retry_that_succeeds_is_recorded_as_sent(dbs):
    fake = FakeTransport()
    fake.fail_with = smtplib.SMTPServerDisconnected("dropped")
    _job(dbs, send_mode=True, transport=fake)
    fake.fail_with = None
    retry = _job(dbs, send_mode=True, transport=fake)
    assert (retry.sent, retry.retried) == (1, 1)
    assert len(fake.sent) == 1
    assert _sends(dbs[0]) == [(1, "weekly", WEEK, "sent", 2, True)]


def test_only_user_sends_to_that_reader_alone(dbs):
    asyncio.run(
        _run(
            dbs[0],
            "INSERT INTO social_follows (follower_id, target_type, target_uid, notify, notify_changed_at) "
            "VALUES (6, 'place', 'test_place_a', true, now())",
        )
    )
    fake = FakeTransport()
    counts = _job(dbs, send_mode=True, transport=fake, only_user=6)
    assert (counts.readers, counts.sent) == (1, 1)
    assert [to for _from, to in fake.envelopes] == ["reader-6@example.test"]
    assert (
        fake.sent[0]["Subject"]
        == "Our Town Weekly · Testville, Alabama · 7–13 December 2026"
    )
    assert "You follow Testville, Alabama on CommunityOne Navigator" in _text(fake.sent[0])
    assert [s[0] for s in _sends(dbs[0])] == [6]


def test_the_hours_limit_stops_the_run_and_the_next_run_resumes(dbs):
    asyncio.run(
        _run(
            dbs[0],
            "INSERT INTO social_follows (follower_id, target_type, target_uid, notify, notify_changed_at) "
            "VALUES (6, 'place', 'test_place_a', true, now())",
        )
    )
    fake, slept = FakeTransport(), []
    first = _job(
        dbs,
        send_mode=True,
        transport=fake,
        pace=Pace(per_minute=20, per_hour=1),
        sleep=slept.append,
    )
    assert (first.sent, first.left) == (1, 1)
    # The send in the last hour counts against the next run's budget: still at the limit.
    held = _job(
        dbs,
        send_mode=True,
        transport=fake,
        pace=Pace(per_minute=20, per_hour=1),
        sleep=slept.append,
    )
    assert (held.sent, held.left) == (0, 1)
    resumed = _job(
        dbs,
        send_mode=True,
        transport=fake,
        pace=Pace(per_minute=20, per_hour=2),
        sleep=slept.append,
    )
    assert (resumed.sent, resumed.left, resumed.already) == (1, 0, 1)
    assert len(fake.sent) == 2 and slept == []  # one send per run: no gap needed
    assert [s[0] for s in _sends(dbs[0])] == [1, 6]


def test_sends_are_spaced_to_the_minute_limit(dbs):
    asyncio.run(
        _run(
            dbs[0],
            "INSERT INTO social_follows (follower_id, target_type, target_uid, notify, notify_changed_at) "
            "VALUES (6, 'place', 'test_place_a', true, now())",
        )
    )
    slept: list[float] = []
    counts = _job(
        dbs,
        send_mode=True,
        transport=FakeTransport(),
        pace=Pace(per_minute=30, per_hour=100),
        sleep=slept.append,
    )
    assert counts.sent == 2
    assert slept == [2.0]


def test_a_stop_during_the_run_takes_effect_before_the_send(dbs):
    """The claim re-reads the reader's places: turned off after the run loaded them means no email and no row."""
    asyncio.run(
        _run(dbs[0], "UPDATE social_follows SET notify = false WHERE follower_id = 1")
    )

    async def go():
        api = await asyncpg.connect(dbs[0])
        editions = await asyncpg.connect(dbs[1])
        try:
            from core_lib.notify.editions import load_place_weeks

            weeks = await load_place_weeks(
                editions, ["test_place_a"], WEEK, today=TODAY
            )
            return await weekly_email._send_one(
                api,
                1,
                False,
                week=WEEK,
                weeks=weeks,
                site="https://site.example.test",
                secret=SECRET,
                settings=SETTINGS,
                transport=fake,
            )
        finally:
            await api.close()
            await editions.close()

    fake = FakeTransport()
    assert asyncio.run(go()) is None
    assert fake.sent == [] and _sends(dbs[0]) == []


def test_the_logs_hold_no_address_and_no_token(dbs, caplog):
    # A refusal whose text quotes the address, then the retry that sends: both paths logged.
    fake = FakeTransport()
    fake.fail_with = smtplib.SMTPRecipientsRefused(
        {"reader-1@example.test": (550, b"no such user")}
    )
    _job(dbs, send_mode=True, transport=fake)
    fake.fail_with = None
    _job(dbs, send_mode=True, transport=fake)
    assert len(fake.sent) == 1
    text = caplog.text
    assert "email send failed" in text  # the capture works
    assert "@" not in text
    assert "token=" not in text
    assert SECRET not in text
    assert "postgresql://" not in text
    assert all(f"reader-{n}" not in text for n in range(1, 7))
