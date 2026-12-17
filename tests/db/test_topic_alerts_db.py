"""#3578: topic alerts on Postgres (core_lib.notify.topic_alerts, core_lib.notify.alerts, the weekly email's topics).

Two fresh databases inside the throwaway cluster (the shared seed database is not touched): an API database with the
real follows migrations (085, 093, 099, 118, 120, 121) and synthetic readers; and a serving database with synthetic
``jurisdictions``, ``weekly_edition``, ``weekly_edition_item``, ``topic_upcoming`` and ``civicsearch_topic`` rows. Every
email goes to the fake transport; nothing touches the network. Addresses are ``example.test``.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit

import asyncpg
import pytest
from core_lib.email import EmailSettings, FakeTransport, read_token
from core_lib.notify import alerts, topic_alerts, weekly_email
from core_lib.notify.weekly_email import Pace
from loguru import logger

pytestmark = pytest.mark.db

MIGRATIONS = (
    Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
)
API_DB = "topic_alerts_api_test"
SERVING_DB = "topic_alerts_serving_test"
WEEK = date(2026, 12, 7)
TODAY = date(2026, 12, 14)
SECRET = "test-secret-" + "y" * 40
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


def _rows(dsn: str, sql: str) -> list[tuple]:
    async def go() -> list[tuple]:
        conn = await asyncpg.connect(dsn)
        try:
            return [tuple(r.values()) for r in await conn.fetch(sql)]
        finally:
            await conn.close()

    return asyncio.run(go())


# Synthetic readers.
# 1: weekly (default); follows place A (weekly email on) and topic data-centers (alerts on).
# 2: daily; follows place A with its weekly email off, and data-centers.
# 3: follows data-centers but no place: nothing matches.
# 4: follows place B and data-centers; the only data-centers item outside A is in place C.
# 5: follows place A and data-centers with alerts off.
# 6: stopped all email.
# 7: weekly; follows the quiet place Q (weekly email on) and data-centers: a topic alert is news enough.
# 8: sign-in not verified.
API = """
CREATE TABLE "user" (
    user_id SERIAL PRIMARY KEY, username TEXT, email TEXT NOT NULL, is_verified BOOLEAN, is_active BOOLEAN
);
CREATE TABLE tag (
    tag_id TEXT PRIMARY KEY, label TEXT, description TEXT, category TEXT, breadcrumb TEXT, icon TEXT,
    source_code TEXT, vocabulary TEXT
);
INSERT INTO "user" (username, email, is_verified, is_active)
SELECT 'test-user-' || n, 'reader-' || n || '@example.test', n <> 8, true FROM generate_series(1, 8) AS n;
"""
FOLLOWS = """
INSERT INTO social_follows (follower_id, target_type, target_uid, notify, notify_changed_at) VALUES
    (1, 'place', 'test_place_a', true, now()),  (1, 'topic', 'data-centers', true, now()),
    (2, 'place', 'test_place_a', false, now()), (2, 'topic', 'data-centers', true, now()),
    (3, 'topic', 'data-centers', true, now()),
    (4, 'place', 'test_place_b', true, now()),  (4, 'topic', 'data-centers', true, now()),
    (5, 'place', 'test_place_a', true, now()),  (5, 'topic', 'data-centers', false, now()),
    (6, 'place', 'test_place_a', true, now()),  (6, 'topic', 'data-centers', true, now()),
    (7, 'place', 'test_place_q', true, now()),  (7, 'topic', 'data-centers', true, now()),
    (8, 'place', 'test_place_a', true, now()),  (8, 'topic', 'data-centers', true, now());
INSERT INTO user_email_pref (user_id, alert_frequency) VALUES (2, 'daily');
INSERT INTO user_email_pref (user_id, all_off_at) VALUES (6, now());
"""

SERVING = """
CREATE TABLE jurisdictions (jurisdiction_id TEXT, name TEXT, display_name TEXT, state_name TEXT);
CREATE TABLE weekly_edition (
    jurisdiction_id TEXT, week_start DATE, edition_kind TEXT, display_name TEXT, meeting_count INT, decision_count INT,
    is_quiet BOOLEAN, PRIMARY KEY (jurisdiction_id, week_start)
);
CREATE TABLE weekly_edition_item (
    weekly_edition_item_id TEXT PRIMARY KEY, jurisdiction_id TEXT, week_start DATE, section TEXT, rank_in_section INT,
    from_jurisdiction_id TEXT, title TEXT, summary TEXT, source_kind TEXT, source_id TEXT, source_url TEXT,
    start_seconds INT, occurred_on DATE
);
CREATE TABLE civicsearch_topic (topic_id INT PRIMARY KEY, name TEXT, query_id TEXT, source TEXT);
CREATE TABLE topic_upcoming (
    topic_upcoming_id TEXT PRIMARY KEY, topic_id INT NOT NULL, topic_slug TEXT NOT NULL, kind TEXT NOT NULL,
    match_basis TEXT NOT NULL, item_date DATE NOT NULL, item_time TEXT, jurisdiction_id TEXT, jurisdiction_name TEXT,
    state_code TEXT NOT NULL, body_name TEXT, title TEXT, source_url TEXT NOT NULL, source_label TEXT NOT NULL,
    matched_text TEXT NOT NULL, tentative BOOLEAN NOT NULL DEFAULT false
);
INSERT INTO jurisdictions VALUES
    ('test_place_a', 'Testville', 'Testville', 'Alabama'),
    ('test_place_b', 'Otherton', 'Otherton', 'Alabama'),
    ('test_place_q', 'Quietville', 'Quietville', 'Alabama');
INSERT INTO weekly_edition VALUES
    ('test_place_a', '2026-12-07', 'place', 'Testville, Alabama', 1, 1, false),
    ('test_place_q', '2026-12-07', 'place', 'Quietville, Alabama', 0, 0, true);
INSERT INTO weekly_edition_item VALUES
    ('d1', 'test_place_a', '2026-12-07', 'decisions', 1, 'test_place_a', 'Council approves the test budget',
     NULL, 'decision', 'dec-1', 'https://video.example.test/1', NULL, '2026-12-08');
-- A CivicSearch theme with the same slug and a lower id must not name the alert.
INSERT INTO civicsearch_topic VALUES
    (1, 'THEME NAME', 'data-centers', 'civicsearch'),
    (100001, 'Data centers', 'data-centers', 'curated'),
    (100002, 'Housing', 'housing', 'curated');
INSERT INTO topic_upcoming VALUES
    ('u-agenda', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-16', '6:00 PM', 'test_place_a',
     NULL, 'AL', 'Test City Council', 'Regular meeting', 'https://agenda.example.test/1', 'Agenda',
     'AGENDA PASSAGE about a <mark>data center</mark>', false),
    ('u-notice', 100001, 'data-centers', 'hearing', 'official_notice', '2026-12-18', NULL, 'test_place_a',
     'Testville', 'AL', NULL, 'Public hearing on the test rezoning', 'https://notice.example.test/1', 'Official notice',
     'NOTICE PASSAGE', true),
    ('u-guess', 100001, 'data-centers', 'meeting', 'place_discussed_before', '2026-12-17', NULL, 'test_place_a',
     'Testville', 'AL', 'Test Planning Board', 'GUESSED MEETING', 'https://agenda.example.test/guess', 'Meeting page',
     'TRANSCRIPT PASSAGE', false),
    ('u-org', 100001, 'data-centers', 'event', 'hosted_by_org', '2026-12-17', NULL, 'test_place_a',
     'Testville', 'AL', NULL, 'NONPROFIT EVENT', 'https://org.example.test/event', 'Event page', 'ORG PASSAGE', false),
    ('u-past', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-10', NULL, 'test_place_a',
     NULL, 'AL', NULL, 'PAST MEETING', 'https://agenda.example.test/past', 'Agenda', 'PAST PASSAGE', false),
    ('u-elsewhere', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-16', NULL, 'test_place_c',
     NULL, 'AL', NULL, 'ELSEWHERE MEETING', 'https://agenda.example.test/c', 'Agenda', 'C PASSAGE', false),
    ('u-housing', 100002, 'housing', 'meeting', 'agenda_text', '2026-12-16', NULL, 'test_place_a',
     NULL, 'AL', NULL, 'HOUSING MEETING', 'https://agenda.example.test/h', 'Agenda', 'H PASSAGE', false),
    ('u-quiet', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-17', NULL, 'test_place_q',
     NULL, 'AL', 'Quietville Commission', NULL, 'https://agenda.example.test/q', 'Agenda', 'Q PASSAGE', false);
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
            *(_migration(p) for p in ("085", "093", "099", "118", "120", "121")),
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


def _daily(dbs, day: date = TODAY, **kwargs) -> alerts.AlertRunCounts:
    async def go():
        api = await asyncpg.connect(dbs[0])
        serving = await asyncpg.connect(dbs[1])
        try:
            return await alerts.run(
                api,
                serving,
                day=day,
                settings=SETTINGS,
                pace=FAST,
                sleep=lambda _s: None,
                **kwargs,
            )
        finally:
            await api.close()
            await serving.close()

    return asyncio.run(go())


def _weekly(dbs, **kwargs) -> weekly_email.RunCounts:
    async def go():
        api = await asyncpg.connect(dbs[0])
        serving = await asyncpg.connect(dbs[1])
        try:
            return await weekly_email.run(
                api,
                serving,
                week=WEEK,
                today=TODAY,
                settings=SETTINGS,
                pace=FAST,
                sleep=lambda _s: None,
                **kwargs,
            )
        finally:
            await api.close()
            await serving.close()

    return asyncio.run(go())


def _matches(api_dsn: str) -> list[tuple]:
    return _rows(
        api_dsn,
        "SELECT m.user_id, m.topic_upcoming_id, s.kind FROM alert_match m "
        "LEFT JOIN email_send s ON s.email_send_id = m.email_send_id ORDER BY 1, 2",
    )


def _sends(api_dsn: str) -> list[tuple]:
    return _rows(
        api_dsn,
        "SELECT user_id, kind, period_key, status FROM email_send ORDER BY user_id, kind",
    )


def _by_to(fake: FakeTransport) -> dict:
    return {
        to: mime for (_from, to), mime in zip(fake.envelopes, fake.sent, strict=True)
    }


def _text(mime) -> str:
    return mime.get_body(("plain",)).get_content()


def _html(mime) -> str:
    return mime.get_body(("html",)).get_content()


GUESSES = (
    "GUESSED MEETING",
    "NONPROFIT EVENT",
    "PAST MEETING",
    "ELSEWHERE MEETING",
    "HOUSING MEETING",
)
PASSAGES = ("AGENDA PASSAGE", "NOTICE PASSAGE", "TRANSCRIPT PASSAGE")


def test_a_dry_run_counts_matches_and_writes_nothing(dbs):
    fake = FakeTransport()
    counts = _daily(dbs, transport=fake)
    # Readers 1, 2, 4 and 7 have a topic alert on and a followed place (3 has no place; 5 is off; 6 stopped all; 8
    # isn't verified). Confirmed items: 1 and 2 get the agenda and the notice in A; 7 the quiet place's agenda; 4 none.
    assert (counts.matches.readers, counts.matches.found, counts.matches.new) == (
        4,
        5,
        5,
    )
    # Only reader 2 chose daily.
    assert (counts.readers, counts.to_send, counts.items, counts.sent) == (1, 1, 2, 0)
    assert fake.sent == []
    assert _matches(dbs[0]) == [] and _sends(dbs[0]) == []


def test_matching_records_confirmed_items_only_never_guesses(dbs):
    async def go():
        api = await asyncpg.connect(dbs[0])
        serving = await asyncpg.connect(dbs[1])
        try:
            first, _ = await topic_alerts.match(api, serving, today=TODAY, record=True)
            again, _ = await topic_alerts.match(api, serving, today=TODAY, record=True)
            return first, again
        finally:
            await api.close()
            await serving.close()

    first, again = asyncio.run(go())
    assert (first.found, first.new) == (5, 5)
    assert (again.found, again.new) == (5, 0)  # the unique key: a rerun adds nothing
    assert _matches(dbs[0]) == [
        (1, "u-agenda", None),
        (1, "u-notice", None),
        (2, "u-agenda", None),
        (2, "u-notice", None),
        (7, "u-quiet", None),
    ]


def test_the_daily_email_goes_to_daily_readers_once(dbs, caplog):
    fake = FakeTransport()
    counts = _daily(dbs, send_mode=True, transport=fake)
    assert (counts.sent, counts.failed, counts.items) == (1, 0, 2)
    assert [to for _f, to in fake.envelopes] == ["reader-2@example.test"]
    mime = fake.sent[0]
    assert mime["Subject"] == "Coming up on Data centers: 2 new items"
    text, body = _text(mime), _html(mime)
    assert (
        "Testville, AL · Test City Council: Regular meeting (16 December 2026, 6:00 PM)"
        in text
    )
    assert "https://agenda.example.test/1" in text
    assert (
        "Public hearing on the test rezoning (18 December 2026 (date tentative))"
        in text
    )
    for absent in GUESSES + PASSAGES + ("<mark>", "THEME NAME"):
        assert absent not in text and absent not in body
    assert (
        "Stop alerts for Data centers: https://site.example.test/unsubscribe?token="
        in text
    )
    assert "You follow Data centers on CommunityOne Navigator, with daily alerts on" in text
    assert mime["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    # Reader 2's matches are marked with the daily send; everyone else's wait for the Monday email.
    assert _matches(dbs[0]) == [
        (1, "u-agenda", None),
        (1, "u-notice", None),
        (2, "u-agenda", "alert_daily"),
        (2, "u-notice", "alert_daily"),
        (7, "u-quiet", None),
    ]
    assert _sends(dbs[0]) == [(2, "alert_daily", TODAY, "sent")]
    # A rerun the same day, and the next day with nothing new, send nothing.
    again = _daily(dbs, send_mode=True, transport=fake)
    tomorrow = _daily(
        dbs, day=TODAY + timedelta(days=1), send_mode=True, transport=fake
    )
    assert (again.sent, again.readers, tomorrow.sent, tomorrow.readers) == (0, 0, 0, 0)
    assert len(fake.sent) == 1
    # Logs: counts only. No address, no topic, no place.
    assert (
        "@" not in caplog.text
        and "data-centers" not in caplog.text
        and "test_place" not in caplog.text
    )


def test_the_weekly_email_holds_your_topics_this_week(dbs):
    fake = FakeTransport()
    counts = _weekly(dbs, send_mode=True, transport=fake)
    by_to = _by_to(fake)
    # Reader 1: place news and topic alerts. Reader 7: a quiet place, but a topic alert is news enough (Decision 9).
    # Reader 5 gets the place paper with no topics (alerts off). Reader 2 chose daily and has the place's weekly email
    # off: no weekly email.
    assert sorted(by_to) == [
        "reader-1@example.test",
        "reader-5@example.test",
        "reader-7@example.test",
    ]
    assert (counts.sent, counts.with_topics) == (3, 2)
    assert "YOUR TOPICS THIS WEEK" not in _text(by_to["reader-5@example.test"])

    one = by_to["reader-1@example.test"]
    text = _text(one)
    assert one["Subject"] == "Our Town Weekly · Testville, Alabama · 7–13 December 2026"
    assert "Council approves the test budget" in text
    assert "YOUR TOPICS THIS WEEK" in text and "Your topics this week" in _html(one)
    assert "Regular meeting (16 December 2026, 6:00 PM)" in text
    assert "Public hearing on the test rezoning" in text
    for absent in GUESSES + PASSAGES:
        assert absent not in text
    assert "Stop Our Town Weekly for Testville, Alabama:" in text
    assert "Stop alerts for Data centers:" in text
    assert (
        "You follow Testville, Alabama and Data centers on CommunityOne Navigator, with email on"
        in text
    )

    seven = by_to["reader-7@example.test"]
    text7 = _text(seven)
    assert seven["Subject"] == "Your topics this week: Data centers"
    assert "Quietville, Alabama: no meetings recorded this week." in text7
    # No title: the board names it.
    assert "Quietville, AL: Quietville Commission (17 December 2026)" in text7

    assert _matches(dbs[0]) == [
        (1, "u-agenda", "weekly"),
        (1, "u-notice", "weekly"),
        (2, "u-agenda", None),  # daily: left for the daily email
        (2, "u-notice", None),
        (7, "u-quiet", "weekly"),
    ]
    # A match goes out once: a rerun of the week sends nothing, and the daily job doesn't resend weekly matches.
    again = _weekly(dbs, send_mode=True, transport=fake)
    assert again.sent == 0 and len(fake.sent) == 3


def test_a_weekly_dry_run_counts_topic_alerts_without_writing(dbs):
    counts = _weekly(dbs, transport=FakeTransport())
    assert (counts.to_send, counts.with_topics) == (3, 2)
    assert counts.alerts is not None and counts.alerts.new == 5
    assert "2 with topic alerts" in counts.summary(WEEK, dry_run=True)
    assert _matches(dbs[0]) == [] and _sends(dbs[0]) == []


def test_a_topic_stop_link_stops_that_topics_alerts(dbs):
    fake = FakeTransport()
    _daily(dbs, send_mode=True, transport=fake)
    text = _text(fake.sent[0])
    url = next(
        line.split(": ", 1)[1]
        for line in text.splitlines()
        if line.startswith("Stop alerts for Data centers: ")
    )
    claim = read_token(parse_qs(urlsplit(url).query)["token"][0], secret=SECRET)
    assert (claim.user_id, claim.scope, claim.target) == (2, "topic", "data-centers")
    # What POST /api/unsubscribe does for a topic token (api/routes/unsubscribe.py, tested in test_unsubscribe_routes).
    asyncio.run(
        _run(
            dbs[0],
            "UPDATE social_follows SET notify = false WHERE follower_id = 2 AND target_type = 'topic' "
            "AND target_uid = 'data-centers'",
        )
    )
    asyncio.run(
        _run(
            dbs[1],
            "INSERT INTO topic_upcoming VALUES ('u-new', 100001, 'data-centers', 'meeting', 'agenda_text', "
            "'2026-12-20', NULL, 'test_place_a', 'Testville', 'AL', NULL, 'NEW MEETING', "
            "'https://agenda.example.test/new', 'Agenda', 'NEW PASSAGE', false)",
        )
    )
    tomorrow = _daily(
        dbs, day=TODAY + timedelta(days=1), send_mode=True, transport=fake
    )
    assert tomorrow.sent == 0 and len(fake.sent) == 1
    assert (2, "u-new", None) not in _matches(dbs[0])


def test_a_stop_after_matching_keeps_the_alert_out_of_the_email(dbs):
    """Matched, then the reader unfollowed the place: the claim reads the follows again and sends nothing."""

    async def go():
        api = await asyncpg.connect(dbs[0])
        serving = await asyncpg.connect(dbs[1])
        try:
            await topic_alerts.match(api, serving, today=TODAY, record=True)
        finally:
            await api.close()
            await serving.close()

    asyncio.run(go())
    asyncio.run(
        _run(
            dbs[0],
            "DELETE FROM social_follows WHERE follower_id = 2 AND target_type = 'place'",
        )
    )
    fake = FakeTransport()
    counts = _daily(dbs, send_mode=True, transport=fake)
    assert counts.sent == 0 and fake.sent == []


def test_without_topic_upcoming_the_weekly_email_still_goes(dbs, caplog):
    asyncio.run(_run(dbs[1], "DROP TABLE topic_upcoming"))
    fake = FakeTransport()
    counts = _weekly(dbs, send_mode=True, transport=fake)
    assert sorted(to for _f, to in fake.envelopes) == [
        "reader-1@example.test",
        "reader-5@example.test",
    ]
    assert counts.alerts is not None and counts.alerts.unavailable
    assert "YOUR TOPICS THIS WEEK" not in _text(_by_to(fake)["reader-1@example.test"])
    assert "topic_upcoming not found" in caplog.text


def test_items_past_the_fifth_wait_for_the_next_email(dbs):
    """A topic shows 5 lines then "And N more"; only the listed items are marked, so the rest go in the next email."""
    rows = ", ".join(
        f"('u-more-{n}', 100001, 'data-centers', 'meeting', 'agenda_text', '2026-12-2{n}', NULL, 'test_place_a', "
        f"NULL, 'AL', NULL, 'MORE MEETING {n}', 'https://agenda.example.test/more-{n}', 'Agenda', 'P', false)"
        for n in range(5)
    )
    asyncio.run(_run(dbs[1], f"INSERT INTO topic_upcoming VALUES {rows}"))
    fake = FakeTransport()
    first = _daily(dbs, send_mode=True, transport=fake, only_user=2)
    text = _text(fake.sent[0])
    assert (
        first.sent == 1
        and fake.sent[0]["Subject"] == "Coming up on Data centers: 7 new items"
    )
    assert (
        "And 2 more on Data centers: https://site.example.test/stories/data-centers"
        in text
    )
    assert "MORE MEETING 3" not in text and "MORE MEETING 4" not in text
    marked = [r for r in _matches(dbs[0]) if r[0] == 2]
    assert sum(1 for r in marked if r[2] == "alert_daily") == 5
    assert {r[1] for r in marked if r[2] is None} == {"u-more-3", "u-more-4"}
    second = _daily(
        dbs, day=TODAY + timedelta(days=1), send_mode=True, transport=fake, only_user=2
    )
    assert second.sent == 1
    text2 = _text(fake.sent[1])
    assert (
        "MORE MEETING 3" in text2
        and "MORE MEETING 4" in text2
        and "Regular meeting" not in text2
    )
