"""#5716: named CivicPlus files stay one row each, and a called-off meeting is left out.

The two marts' own SQL (and macros) runs over temp tables; the names, ids and dates are test stand-ins.
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest
from scrapers.platforms.discover import missing_board_targets

from api.content_safety import safe_sql

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
PLATFORM = "civicplus_agenda_center"
MACROS = ("meeting_title_terms", "platform_meeting_body_key", "platform_meeting_file_key", "canceled_meeting_title_regex",
          "upcoming_meeting_body_key", "upcoming_meeting_plain_board")

TABLES = """
    CREATE TEMP TABLE tmp_jurisdictions (
        jurisdiction_id text, name text, display_name text, jurisdiction_type text, state_code text, state_name text
    );
    INSERT INTO tmp_jurisdictions VALUES ('j1', 'Testville', 'Testville', 'town', 'MA', 'Massachusetts');
    CREATE TEMP TABLE tmp_platform_meeting (
        platform_meeting_id text, platform text, portal text, jurisdiction_id text, state_code text, state text,
        meeting_date date, meeting_time text, title text, body_name text, location text, agenda_url text,
        minutes_url text, video_url text, detail_url text, fetched_at timestamp
    );
    CREATE TEMP TABLE tmp_stg_bronze_platform_meeting (platform_meeting_id text, is_canceled boolean);
    CREATE TEMP TABLE tmp_meeting_body_type_pattern (priority int, pattern text, body_type text);
    CREATE TEMP TABLE tmp_meeting_body_type_label (body_type text, body_type_label text);
    CREATE TEMP TABLE tmp_place_transcribed_meeting (jurisdiction_id text, meeting_date date, video_id text);
    CREATE TEMP TABLE tmp_meeting_official_document (
        jurisdiction_id text, video_id text, document_url text, is_this_meeting boolean
    );
    CREATE TEMP TABLE tmp_event_meeting (video_id text);
    CREATE TEMP TABLE tmp_meeting_body_type (video_id text, jurisdiction_id text, meeting_date date, body_type text);
    CREATE TEMP TABLE tmp_meeting_openpublica (
        meeting_id text, jurisdiction_id text, meeting_date date, video_id text, in_our_archive boolean
    );
    CREATE TEMP TABLE tmp_meeting_source_map (source_id text, meeting_date date);
    CREATE TEMP TABLE tmp_bronze_meeting_agenda_item (jurisdiction_id text, url_sha256 text, items text[]);
    CREATE TEMP TABLE tmp_event_meeting_document (
        event_meeting_document_id text, jurisdiction_id text, state_code text, state text, doc_date date,
        body_name text, meeting_title text, document_url text, document_type text, source text, created_at timestamp
    );
    CREATE TEMP TABLE tmp_bronze_event_youtube (
        video_id text, jurisdiction_id text, state_code text, state text, title text, event_date date, video_url text,
        duration_minutes int, last_updated timestamp, loaded_at timestamp
    );
    CREATE TEMP TABLE tmp_int_city_calendar_meeting (
        city_calendar_meeting_id text, jurisdiction_id text, body_name text, meeting_date date, meeting_time text,
        location text, source_url text, fetched_at timestamptz
    );
"""

CANCELED = [
    "Cancellation - City Council",
    "Canceled",
    "CANCELLED",
    "Notice of Cancellation",
    "Notice: Cancellation of December 23, City Council Meeting",
    "Planning Commission - CANCELLATION NOTICE",
    "City Council Regular Meeting - Notice of Meeting Cancellation",
    "Airport Advisory Board Cancellation",
    "CANCELED_Parks and Recreation Advisory Board Meeting",
    "*CANCELLED* Select Board Agenda",
]
STILL_ON = [
    "Board of County Commissioners: Requests for Cancellation of Taxes",
    "Budget Meeting - subject to cancellation",
    "Special Called Meeting (Cancellation from February 2)",
    "Hearing on the cancellation fee schedule",
]


def _render(path: str) -> str:
    raw = (DBT / path).read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", raw, flags=re.DOTALL)
    macros = "".join((DBT / "macros" / f"{name}.sql").read_text(encoding="utf-8") for name in MACROS)
    return jinja2.Environment().from_string(macros + raw).render(
        ref=lambda name: f"tmp_{name}", source=lambda _, name: f"tmp_{name}"
    )


def _meeting(cur, key: str, day: str, *, platform: str = PLATFORM, title: str | None = None,
             body: str | None = "Select Board", agenda: str | None = None, minutes: str | None = None) -> None:
    cur.execute(
        f"INSERT INTO tmp_platform_meeting VALUES (%s, %s, 'a.gov', 'j1', 'MA', 'Massachusetts', {day}, NULL, %s, %s, "
        "NULL, %s, %s, NULL, NULL, now())",
        (key, platform, title, body, agenda, minutes),
    )


def _file(n: int, host: str = "a.gov", kind: str = "Agenda") -> str:
    return f"https://{host}/AgendaCenter/ViewFile/{kind}/_12072026-{n}"


def _meetings(cur, day: str) -> None:
    """One board's day: a regular meeting, its www copy, a work session, a minutes-only file, two odd links."""
    _meeting(cur, "cp-regular", day, title="Select Board Agenda", agenda=_file(1899))
    _meeting(cur, "cp-regular-www", day, title="Select Board Agenda", agenda=_file(1899, "www.a.gov"))
    _meeting(cur, "cp-work", day, title="Select Board Work Session Agenda", agenda=_file(1900))
    _meeting(cur, "cp-minutes", day, title="Select Board Agenda", minutes=_file(1901, kind="Minutes"))
    _meeting(cur, "cp-odd-1", day, agenda="https://a.gov/one.pdf")
    _meeting(cur, "cp-odd-2", day, agenda="https://a.gov/two.pdf")
    _meeting(cur, "legistar", day, platform="legistar", body="Select Board", agenda="https://l.gov/a")
    _meeting(cur, "granicus", day, platform="granicus", body="Select Board", agenda="https://g.gov/a")
    for i, title in enumerate(CANCELED):
        _meeting(cur, f"off-{i}", day, title=title, body=None, agenda=_file(2000 + i))
    for i, title in enumerate(STILL_ON):
        _meeting(cur, f"on-{i}", day, title=title, body=None, agenda=_file(3000 + i))


#: The CivicPlus files stay one row each (the www copy merged), Legistar and Granicus are one meeting as before.
KEPT = {"cp-regular", "cp-work", "cp-minutes", "cp-odd-1", "cp-odd-2", *(f"on-{i}" for i in range(len(STILL_ON)))}


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cursor:
            cursor.execute(TABLES)
            yield cursor
    finally:
        conn.rollback()
        conn.close()


@pytest.mark.db
def test_the_place_list_keeps_every_civicplus_file(cur) -> None:
    _meetings(cur, "date '2026-12-07'")
    model = _render("models/marts/place_platform_meeting.sql")
    cur.execute(f"CREATE TEMP TABLE tmp_place_platform_meeting AS {model}")
    cur.execute("SELECT platform_meeting_id FROM tmp_place_platform_meeting")
    kept = {r[0] for r in cur.fetchall()}
    assert kept - {"legistar", "granicus"} == KEPT and len(kept & {"legistar", "granicus"}) == 1
    cur.execute(_render("tests/assert_place_platform_meeting_one_per_body_day.sql"))
    assert cur.fetchall() == []


@pytest.mark.db
def test_an_agendas_items_reach_its_own_meeting_only(cur) -> None:
    """#5814: matched on the agenda's address; an agenda with nothing worth saying, or not read, is null."""
    _meetings(cur, "date '2026-12-07'")
    for url, items in ((_file(1900), ["Rezoning of the old mill"]), ("https://a.gov/one.pdf", [])):
        cur.execute(
            "INSERT INTO tmp_bronze_meeting_agenda_item VALUES "
            "('j1', encode(sha256(convert_to(%s, 'UTF8')), 'hex'), %s::text[])", (url, items))
    cur.execute(f"CREATE TEMP TABLE tmp_place_platform_meeting AS {_render('models/marts/place_platform_meeting.sql')}")
    cur.execute("SELECT platform_meeting_id, agenda_items FROM tmp_place_platform_meeting WHERE agenda_items IS NOT NULL")
    assert cur.fetchall() == [("cp-work", ["Rezoning of the old mill"])]


@pytest.mark.db
def test_a_board_type_never_hides_a_civicplus_file_behind_a_recording(cur) -> None:
    """One recorded committee meeting and two committees' files that day: which one it records isn't known."""
    cur.execute("INSERT INTO tmp_meeting_body_type_pattern VALUES (1, 'committee', 'committee')")
    cur.execute("INSERT INTO tmp_place_transcribed_meeting VALUES ('j1', '2026-12-07', 'v1'), ('j1', '2026-12-08', 'v2')")
    cur.execute("INSERT INTO tmp_meeting_body_type VALUES ('v1', 'j1', '2026-12-07', 'committee'), "
                "('v2', 'j1', '2026-12-08', 'committee')")
    _meeting(cur, "farm", "date '2026-12-07'", body="Farm Committee", agenda=_file(1))
    _meeting(cur, "library", "date '2026-12-07'", body="Library Committee", agenda=_file(2))
    _meeting(cur, "alone", "date '2026-12-08'", body="Farm Committee", agenda=_file(3))  # one-to-one, as before
    cur.execute(f"SELECT platform_meeting_id FROM ({_render('models/marts/place_platform_meeting.sql')}) p ORDER BY 1")
    assert cur.fetchall() == [("farm",), ("library",)]


@pytest.mark.db
def test_a_file_already_on_a_recordings_page_is_not_listed_again(cur) -> None:
    """#5760: a recorded meeting shows once. Another board's file that day, or one only nearby in date, stays."""
    cur.execute("INSERT INTO tmp_place_transcribed_meeting VALUES ('j1', '2026-12-07', 'v1')")
    cur.execute("INSERT INTO tmp_meeting_official_document VALUES (%s, %s, %s, true), (%s, %s, %s, false), (%s, %s, %s, true)",
                ("j1", "v1", _file(1), "j1", "v1", _file(2), "j1", "unlisted", _file(3)))
    for key, n in (("recorded", 1), ("nearby", 2), ("recording-not-listed", 3), ("other-board", 4)):
        _meeting(cur, key, "date '2026-12-07'", agenda=_file(n))
    cur.execute(f"CREATE TEMP TABLE tmp_place_platform_meeting AS {_render('models/marts/place_platform_meeting.sql')}")
    cur.execute("SELECT platform_meeting_id FROM tmp_place_platform_meeting ORDER BY 1")
    assert [r[0] for r in cur.fetchall()] == ["nearby", "other-board", "recording-not-listed"]


@pytest.mark.db
def test_an_open_publica_meeting_matches_on_its_corrected_day(cur) -> None:
    """#5707: Open Publica dates the council a day late; meeting_source_map holds the day the list shows."""
    cur.execute("INSERT INTO tmp_meeting_body_type_pattern VALUES (1, 'council', 'council')")
    cur.execute("INSERT INTO tmp_meeting_openpublica VALUES ('late', 'j1', '2026-12-08', NULL, false), "
                "('week', 'j1', '2026-12-14', NULL, false)")
    cur.execute("INSERT INTO tmp_meeting_body_type VALUES ('openpublica:late', 'j1', '2026-12-08', 'council'), "
                "('openpublica:week', 'j1', '2026-12-14', 'council')")
    cur.execute("INSERT INTO tmp_meeting_source_map VALUES ('openpublica:late', '2026-12-07')")
    for key, day in (("first", "2026-12-07"), ("second", "2026-12-14"), ("third", "2026-12-21")):
        _meeting(cur, key, f"date '{day}'", platform="legistar", body="City Council", agenda=f"https://l.gov/{key}")
    cur.execute(f"SELECT platform_meeting_id, openpublica_meeting_id "
                f"FROM ({_render('models/marts/place_platform_meeting.sql')}) p ORDER BY meeting_date")
    assert cur.fetchall() == [("first", "late"), ("second", "week"), ("third", None)]


@pytest.mark.db
def test_the_coming_up_list_keeps_every_civicplus_file(cur) -> None:
    day = "current_date + 7"
    _meetings(cur, day)
    _meeting(cur, "cp-finance", day, body="Finance Committee", title="Finance Committee Agenda", agenda=_file(1950))
    # As today: a livestream that day is taken to be a posted meeting, an agenda a platform row links is that meeting,
    # and another agenda of the same board stays apart from a CivicPlus row.
    for video, when, title in (("v1", day, "Select Board Meeting"), ("v2", "current_date + 8", "Council Meeting"),
                               ("v3", "current_date + 9", "Cancellation - City Council Meeting")):
        cur.execute(
            f"INSERT INTO tmp_bronze_event_youtube VALUES ('{video}', 'j1', 'MA', 'Massachusetts', '{title}', {when}, "
            "NULL, 0, now(), now())"
        )
    for doc, title, url in (("own", "Finance Committee", "https://a.gov/own.pdf"),
                            ("off", "Finance Committee - Notice of Cancellation", "https://a.gov/off.pdf"),
                            ("linked", "Select Board", _file(1900))):
        cur.execute(
            f"INSERT INTO tmp_event_meeting_document VALUES ('{doc}', 'j1', 'MA', 'Massachusetts', {day}, "
            f"'Finance Committee', '{title}', '{url}', 'agenda', 'own_website', now())"
        )
    cur.execute(f"SELECT source_key FROM ({_render('models/marts/upcoming_meeting.sql')}) u")
    kept = {r[0].removeprefix("platform:") for r in cur.fetchall()}
    assert kept - {"legistar", "granicus"} == KEPT | {"cp-finance", "agenda:own", "youtube:v2"}
    assert len(kept & {"legistar", "granicus"}) == 1


def _calendar(cur, key: str, body: str, days: int, at: str = "7:00 PM", place: str = "City Hall, 56 Church Street") -> None:
    cur.execute(
        "INSERT INTO tmp_int_city_calendar_meeting VALUES (%s, 'j1', %s, current_date + %s, %s, %s, 'https://a.gov/c', now())",
        (key, body, days, at, place),
    )


def _coming_up(cur) -> dict[str, tuple]:
    cur.execute(f"SELECT source_key, meeting_time, location FROM ({_render('models/marts/upcoming_meeting.sql')}) u")
    return {r[0]: r[1:] for r in cur.fetchall()}


@pytest.mark.db
def test_a_place_with_no_video_is_listed_from_its_own_calendar(cur) -> None:
    """#5780: the calendar's meetings are coming up, with time and place; past, canceled and far-off ones aren't."""
    _calendar(cur, "council", "City Council", 5)
    _calendar(cur, "canceled", "Planning Commission - CANCELED", 5)
    _calendar(cur, "held", "City Council", -5)
    _calendar(cur, "typo", "City Council", 4000)
    assert _coming_up(cur) == {"calendar:council": ("7:00 PM", "City Hall, 56 Church Street")}


@pytest.mark.db
def test_a_meeting_on_the_calendar_and_an_agenda_page_counts_once(cur) -> None:
    """#5780: the agenda's row stays and takes the calendar's time and place; another board that day is its own row."""
    _meeting(cur, "council-file", "current_date + 5", body="City Council", title="City Council Agenda", agenda=_file(1))
    _calendar(cur, "council", "City Council Meeting", 5)
    _calendar(cur, "planning", "Planning Commission", 5, "5:30 PM", "Room 2")
    assert _coming_up(cur) == {
        "platform:council-file": ("7:00 PM", "City Hall, 56 Church Street"),
        "calendar:planning": ("5:30 PM", "Room 2"),
    }


@pytest.mark.db
def test_two_sessions_of_one_board_give_the_agenda_neither_time(cur) -> None:
    """#5780: which of the two the agenda is for can't be told, so nothing is guessed."""
    _meeting(cur, "council-file", "current_date + 5", body="City Council", agenda=_file(1))
    _calendar(cur, "early", "City Council", 5, "4:00 PM")
    _calendar(cur, "late", "City Council", 5, "7:00 PM")
    assert _coming_up(cur) == {"platform:council-file": (None, None)}


@pytest.mark.db
def test_a_file_with_no_board_named_may_be_the_calendars_meeting(cur) -> None:
    """#5780: counted once, as the file, rather than twice."""
    _meeting(cur, "unnamed", "current_date + 5", body=None, agenda=_file(1))
    _calendar(cur, "council", "City Council", 5)
    _calendar(cur, "next", "City Council", 12)
    assert set(_coming_up(cur)) == {"platform:unnamed", "calendar:next"}


@pytest.mark.db
def test_a_livestream_on_a_calendar_meetings_day_is_that_meeting(cur) -> None:
    _calendar(cur, "council", "City Council", 5)
    cur.execute("INSERT INTO tmp_bronze_event_youtube VALUES ('v1', 'j1', 'MA', 'Massachusetts', 'City Council Meeting', "
                "current_date + 5, NULL, 0, now(), now())")
    assert set(_coming_up(cur)) == {"calendar:council"}


@pytest.mark.db
def test_a_site_that_refused_under_one_name_is_not_asked_under_the_other(cur) -> None:
    cur.execute(
        """
        CREATE SCHEMA IF NOT EXISTS bronze;
        CREATE TABLE bronze.bronze_platform_meeting (platform text, portal text, body_name text);
        CREATE TABLE bronze.bronze_platform_portal (
            platform text, portal text, portal_url text, jurisdiction_id text, state_code text, found_via text,
            data_center boolean, status text, detail text, checked_at timestamptz
        );
        """
    )
    portals = [("x.gov", "ok", 0), ("www.x.gov", "blocked", 1), ("www.y.gov", "ok", 0), ("y.gov", "blocked", 1),
               ("old.gov", "ok", 0), ("www.old.gov", "blocked", 30), ("free.gov", "ok", 0)]
    for portal, status, days_ago in portals:
        cur.execute("INSERT INTO bronze.bronze_platform_meeting VALUES (%s, %s, NULL)", (PLATFORM, portal))
        cur.execute(
            "INSERT INTO bronze.bronze_platform_portal VALUES (%s, %s, %s, 'j1', 'MA', 'survey', false, %s, '', "
            "now() - make_interval(days => %s))",
            (PLATFORM, portal, f"https://{portal}/AgendaCenter", status, days_ago),
        )
    assert {t.portal for t in missing_board_targets(cur, PLATFORM)} == {"old.gov", "www.old.gov", "free.gov"}


@pytest.mark.db
def test_the_place_lists_safety_filter_drops_an_unsafe_title(cur) -> None:
    cur.execute(
        "SELECT p.meeting_title FROM (VALUES ('Select Board', NULL), ('XXX adult videos', NULL), "
        "('Agenda', 'Online Casino')) AS p (meeting_title, body_name) WHERE "
        + safe_sql("p.meeting_title", "p.body_name")
    )
    assert cur.fetchall() == [("Select Board",)]
