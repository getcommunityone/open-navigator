"""#5725 on a real Postgres: which portals the nightly read lists, and that a second read never takes a value away.

The throwaway cluster of ``conftest.py``, in a database of its own; the portals, meetings and addresses are stand-ins.
"""

from __future__ import annotations

from datetime import date, timedelta

import psycopg2
import pytest
from scrapers.platforms.discover import PortalTarget, due_targets, one_host_refused
from scrapers.platforms.model import (
    CaptionCue,
    MeetingCaption,
    PlatformMeeting,
    PortalResult,
)
from scrapers.platforms.run import write_due
from scrapers.platforms.store import MEETING_TABLE, PORTAL_TABLE, PlatformStore

CP = "civicplus_agenda_center"
TODAY = date.today()


@pytest.fixture
def store(seeded_db: str):
    """The reader's own tables, in a fresh database that is dropped afterwards."""
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("CREATE DATABASE platform_due_5725")
    held = PlatformStore(seeded_db.replace("/postgres?", "/platform_due_5725?"))
    try:
        held.ensure_tables()
        yield held
    finally:
        held.close()
        with admin.cursor() as cur:
            cur.execute("DROP DATABASE platform_due_5725 WITH (FORCE)")
        admin.close()


def _portal(store, platform: str, portal: str, *, status: str = "ok", hours_ago: float = 200, state: str = "MA",
            jurisdiction: str = "j1", url: str | None = None, detail: str = "") -> None:
    with store._conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO {PORTAL_TABLE} (platform, portal, portal_url, jurisdiction_id, state_code, found_via, "
            "status, detail, checked_at) VALUES (%s, %s, %s, %s, %s, 'survey', %s, %s, "
            "now() - make_interval(secs => %s))",
            (platform, portal, url or f"https://{portal}/", jurisdiction, state, status, detail, hours_ago * 3600),
        )


def _meeting(store, platform: str, portal: str, days: int, uid: str | None = None, **held) -> None:
    cols = {
        "platform": platform, "meeting_uid": uid or f"{portal}:{days}", "portal": portal,
        "meeting_date": TODAY + timedelta(days=days), "transcription_status": "no_video", **held,
    }
    with store._conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO {MEETING_TABLE} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
            list(cols.values()),
        )


def _due(store, **kw):
    with store._conn.cursor() as cur:
        return due_targets(cur, **kw)


@pytest.mark.db
def test_the_list_is_grouped_and_each_group_has_its_own_wait(store) -> None:
    for portal, status, hours, meeting in [
        ("soon.gov", "ok", 21, 3),
        ("today.gov", "empty", 30, 0),
        ("fresh.gov", "ok", 19, 3),  # read under 20 hours ago
        ("recent.gov", "ok", 69, -14),
        ("recent-fresh.gov", "ok", 67, -14),  # a recent meeting: every third night
        ("old-meeting.gov", "ok", 21, -15),  # quiet, and not a week since the read
        ("quiet-older.gov", "ok", 400, 8),
        ("quiet.gov", "empty", 200, None),
        ("quiet-sixth-night.gov", "ok", 141, None),
        ("quiet-fresh.gov", "ok", 138, None),
        ("failed.gov", "error", 22, 2),  # one bad night says nothing about the site: its meetings decide
        ("failed-quiet-fresh.gov", "error", 100, None),
        ("no-list.gov", "not_configured", 31 * 24, 2),
        ("no-list-fresh.gov", "not_configured", 29 * 24, 2),
        ("refused.gov", "blocked", 31 * 24, 2),
        ("refused-fresh.gov", "blocked", 29 * 24, 2),
        ("robots.gov", "robots_disallowed", 99 * 24, 2),
    ]:
        _portal(store, CP, portal, status=status, hours_ago=hours)
        if meeting is not None:
            _meeting(store, CP, portal, meeting)

    due = _due(store)

    assert [(t.portal, t.due_group) for t in due] == [
        ("no-list.gov", "not_set_up"), ("refused.gov", "refused"),  # unread longest
        ("quiet-older.gov", "quiet"), ("quiet.gov", "quiet"), ("quiet-sixth-night.gov", "quiet"),
        ("today.gov", "week"), ("failed.gov", "week"), ("soon.gov", "week"), ("recent.gov", "active"),
    ]
    assert [t.portal for t in _due(store)] == [t.portal for t in due]  # the same list each time


@pytest.mark.db
def test_no_portal_is_passed_over_for_good_when_a_night_is_too_short(store) -> None:
    """Three portals a night, five with a meeting every week: the quiet, failed and refused ones still get their turn."""
    for i in range(5):
        _portal(store, CP, f"week{i}.gov", hours_ago=24)
        _meeting(store, CP, f"week{i}.gov", 3)
    for portal, status in [("quiet.gov", "ok"), ("failed.gov", "error"), ("refused.gov", "blocked")]:
        _portal(store, CP, portal, status=status, hours_ago=24)
    read: set[str] = set()
    for _night in range(40):
        tonight = [t.portal for t in _due(store)][:3]
        read |= set(tonight)
        with store._conn.cursor() as cur:
            cur.execute(f"UPDATE {PORTAL_TABLE} SET checked_at = now() WHERE portal = ANY(%s)", (tonight,))
            cur.execute(f"UPDATE {PORTAL_TABLE} SET checked_at = checked_at - interval '1 day'")

    assert {"quiet.gov", "failed.gov", "refused.gov"} <= read


@pytest.mark.db
def test_a_vendor_left_out_whole_is_named(store) -> None:
    assert one_host_refused(store._conn.cursor()) == []
    _portal(store, "boardbook", "meetings.boardbook.org/1", status="blocked", hours_ago=29 * 24)
    _portal(store, "powerdms", "public.powerdms.com/A", status="blocked", hours_ago=31 * 24)
    _portal(store, "legistar", "alpha", status="blocked", hours_ago=1)  # one client, not the vendor

    assert one_host_refused(store._conn.cursor()) == ["boardbook"]


@pytest.mark.db
def test_a_site_that_refused_waits_a_month_under_every_name(store) -> None:
    for portal, status, hours in [
        ("x.gov", "ok", 200), ("www.x.gov", "blocked", 24),
        ("www.y.gov", "blocked", 40 * 24), ("y.gov", "ok", 200),
    ]:
        _portal(store, CP, portal, status=status, hours_ago=hours)
    # One host serves every BoardBook district: a refusal there is the site's.
    _portal(store, "boardbook", "meetings.boardbook.org/1", status="blocked", hours_ago=24)
    _portal(store, "boardbook", "meetings.boardbook.org/2")
    # Each Legistar client is its own government's site.
    _portal(store, "legistar", "alpha", status="blocked", hours_ago=24)
    _portal(store, "legistar", "beta")

    assert {t.portal for t in _due(store)} == {"y.gov", "www.y.gov", "beta"}


@pytest.mark.db
def test_starting_a_read_waits_for_nobody_when_the_tables_are_there(store) -> None:
    reader = psycopg2.connect(store._conn.dsn)
    try:
        with reader.cursor() as cur:  # a dbt build in the middle of reading the table
            cur.execute(f"SELECT count(*) FROM {MEETING_TABLE}")
        with store._conn.cursor() as cur:
            cur.execute("SET statement_timeout = '2s'")
        assert store.ensure_tables() is False
        with store._conn.cursor() as cur:
            cur.execute("SET statement_timeout = 0")
    finally:
        reader.close()


@pytest.mark.db
def test_a_missing_column_is_not_waited_for_long(store, monkeypatch) -> None:
    from scrapers.youtube import schema_guard

    monkeypatch.setattr(schema_guard.set_local_lock_timeout, "__defaults__", ("200ms",))
    with store._conn.cursor() as cur:
        cur.execute(f"ALTER TABLE {MEETING_TABLE} DROP COLUMN votes_json")
    reader = psycopg2.connect(store._conn.dsn)
    try:
        with reader.cursor() as cur:
            cur.execute(f"SELECT count(*) FROM {MEETING_TABLE}")
        with pytest.raises(psycopg2.errors.LockNotAvailable):
            store.ensure_tables()
    finally:
        reader.close()
    assert store.ensure_tables() is True and store.ensure_tables() is False


@pytest.mark.db
def test_only_platforms_with_a_reader_are_listed(store) -> None:
    for platform in ("own_website", "cablecast", "eboard", "novusagenda", "parentsquare", "iqm2"):
        _portal(store, platform, f"{platform}.example.org")

    assert [t.platform for t in _due(store)] == ["iqm2"]
    assert _due(store, platforms=["cablecast"]) == []
    assert _due(store, state_code="al") == []
    assert [t.platform for t in _due(store, state_code="ma")] == ["iqm2"]


@pytest.mark.db
def test_a_civicclerk_tenant_held_under_two_addresses_is_one_read(store) -> None:
    _portal(store, "civicclerk", "annatx.civicclerk.com", hours_ago=240)
    _portal(store, "civicclerk", "annatx.portal.civicclerk.com", hours_ago=240)
    _portal(store, "civicclerk", "gautierms.civicclerk.com", hours_ago=21)
    _meeting(store, "civicclerk", "gautierms.portal.civicclerk.com", 2)  # meetings always land under .portal.

    assert [(t.portal, t.due_group) for t in _due(store)] == [
        ("annatx.portal.civicclerk.com", "quiet"), ("gautierms.civicclerk.com", "week"),
    ]


@pytest.mark.db
def test_a_target_keeps_its_row_and_a_legistar_client_its_video_host(store) -> None:
    _portal(store, "legistar", "dakota", jurisdiction="dakota_27037", state="MN", detail="3 events")
    _portal(store, "legistar", "other", jurisdiction="other_1")
    _portal(store, "granicus", "dakota-new.granicus.com", jurisdiction="dakota_27037", hours_ago=1)
    _portal(store, "granicus", "other.granicus.com", jurisdiction="other_1", hours_ago=1)
    _meeting(store, "legistar", "dakota", -90, video_url_source="granicus_clip",
             video_url="https://dakota.granicus.com/MediaPlayer.php?clip_id=7")

    targets = {t.portal: t for t in _due(store)}

    dakota = targets["dakota"]
    assert (dakota.jurisdiction_id, dakota.state_code, dakota.found_via, dakota.url) == (
        "dakota_27037", "MN", "survey", "https://dakota/")
    assert (dakota.held_status, dakota.held_detail) == ("ok", "3 events")
    assert dakota.granicus_host == "dakota.granicus.com"  # where its held videos play
    assert targets["other"].granicus_host == "other.granicus.com"  # else the government's Granicus portal


def _full(uid: str) -> PlatformMeeting:
    return PlatformMeeting(
        platform="legistar", meeting_uid=uid, portal="c", jurisdiction_id="j1", state_code="MA", body_name="Council",
        title="Council - Regular", meeting_date=TODAY, meeting_time="6:00 PM", location="Town Hall",
        agenda_url="https://c/a.pdf", minutes_url="https://c/m.pdf", video_url="https://c/v",
        video_url_source="granicus_clip", video_clip_id="7", detail_url="https://c/d", agenda_text="1. Roads",
        minutes_text="Approved", votes_json=[{"title": "Roads"}], source_modified_at=None,
        raw={"EventComment": "Regular", "isCanceled": False},
        caption=MeetingCaption("granicus_vtt", None, "vtt", "good evening", [CaptionCue(0.0, 1.0, "good evening")]),
    )


def _result(*meetings: PlatformMeeting, status: str = "ok") -> PortalResult:
    return PortalResult(platform="legistar", portal="c", portal_url="https://c/", jurisdiction_id="j1",
                        state_code="MA", status=status, detail="read", meetings=list(meetings))


HELD = (
    "SELECT body_name, title, meeting_date, meeting_time, location, agenda_url, minutes_url, video_url, "
    "video_url_source, video_clip_id, detail_url, agenda_text, minutes_text, votes_json, has_captions, "
    f"transcription_status, raw, jurisdiction_id, state_code FROM {MEETING_TABLE} WHERE meeting_uid = 'c:1'"
)


def _row(store):
    with store._conn.cursor() as cur:
        cur.execute(HELD)
        return cur.fetchone()


@pytest.mark.db
def test_a_second_read_that_finds_less_takes_nothing_away(store) -> None:
    target = PortalTarget("legistar", "c", "j1", "MA")
    assert write_due(store, _result(_full("c:1")), target) == (1, 1, 1)
    before = _row(store)

    bare = PlatformMeeting(platform="legistar", meeting_uid="c:1", portal="c", jurisdiction_id="other",
                           state_code="TX", raw={"EventComment": None})
    assert write_due(store, _result(bare), target) == (0, 0, 0)

    assert _row(store) == before


@pytest.mark.db
def test_a_second_read_that_finds_more_is_taken_and_counted(store) -> None:
    target = PortalTarget("legistar", "c", "j1", "MA")
    first = PlatformMeeting(platform="legistar", meeting_uid="c:1", portal="c", jurisdiction_id="j1",
                            meeting_date=TODAY, video_url="https://c/v", raw={"isCanceled": False})
    assert write_due(store, _result(first), target) == (1, 0, 0)

    later = _full("c:1")
    later.meeting_date = TODAY + timedelta(days=1)  # moved
    later.raw = {"isCanceled": True}
    new = PlatformMeeting(platform="legistar", meeting_uid="c:2", portal="c", jurisdiction_id="j1",
                          meeting_date=TODAY, agenda_url="https://c/2.pdf")
    assert write_due(store, _result(later, new), target) == (1, 2, 1)

    row = _row(store)
    assert row[2] == TODAY + timedelta(days=1)
    assert row[5] == "https://c/a.pdf" and row[14:17] == (True, "captions", {"isCanceled": True})


@pytest.mark.db
def test_the_other_runs_still_replace_a_held_value(store) -> None:
    store.write_portal(_result(_full("c:1")))
    store.write_portal(_result(PlatformMeeting(platform="legistar", meeting_uid="c:1", portal="c")))

    assert _row(store)[11] is None  # agenda_text, as before this change
