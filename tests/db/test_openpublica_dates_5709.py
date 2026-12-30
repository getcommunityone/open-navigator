"""Open Publica's meeting dates (#5709): the rendered dbt models on a real Postgres (tests/db/conftest.py).

Every place, title, video id and transcript here is made up.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
MODELS = {
    "int_openpublica_meeting__title_date": "intermediate/meeting_date",
    "meeting_openpublica": "marts",
    "int_meeting_copy__overlap": "intermediate",
    "meeting_source_map": "marts",
}
VIDEO = "Abc_123-xyz"
OTHER = "Def_456-uvw"
OP = date(2026, 11, 3)


def _model(name: str) -> str:
    env = jinja2.Environment()
    context = {
        "config": lambda **_k: "",
        "ref": lambda other: f"({_model(other)})" if other in MODELS else f"tmp_{other}",
        "source": lambda _schema, table: f"tmp_{table}",
        "var": lambda _name, default=None: default,
    }
    module = env.from_string((DBT / "macros/date_in_title.sql").read_text(encoding="utf-8")).make_module(context)
    context["date_in_title"] = module.date_in_title
    return env.from_string((DBT / f"models/{MODELS[name]}/{name}.sql").read_text(encoding="utf-8")).render(**context)


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cursor:
            cursor.execute("SET jit = off; SET enable_nestloop = off")  # no statistics on temporary tables: minutes otherwise
            cursor.execute(
                """
                CREATE TEMP TABLE tmp_stg_openpublica__meetings (meeting_id text, government_id text default 'g1', title text,
                    meeting_date date, duration_seconds float8, body_name text default 'Council', summary text, topics jsonb,
                    source_url text, video_id text, video_url text, thumbnail_url text, transcript_url text,
                    openpublica_url text, ingested_at timestamptz);
                CREATE TEMP TABLE tmp_stg_youtube__event (video_id text, title text);
                CREATE TEMP TABLE tmp_stg_bronze_internet_archive_item (youtube_video_id text, title text, creator text);
                CREATE TEMP TABLE tmp_openpublica_jurisdiction_crosswalk (government_id text, jurisdiction_id text,
                    government_name text, state_code text, state_name text);
                INSERT INTO tmp_openpublica_jurisdiction_crosswalk VALUES ('g1','testville_1','Testville, ZZ','ZZ','Zedland');
                CREATE TEMP TABLE tmp_jurisdictions (jurisdiction_id text, name text, jurisdiction_type text);
                INSERT INTO tmp_jurisdictions VALUES ('testville_1','Testville','city');
                CREATE TEMP TABLE tmp_event_meeting (video_id text, event_meeting_id bigint, meeting_date text);
                CREATE TEMP TABLE tmp_int_openpublica_meeting__spoken_date (meeting_id text, spoken_meeting_date date,
                    spoken_weekday text);
                CREATE TEMP TABLE tmp_int_recorded_meeting (video_id text, meeting_date date, state_code text default 'ZZ',
                    state text default 'Zedland', jurisdiction_id text default 'testville_1',
                    jurisdiction_name text default 'Testville', title text);
                CREATE TEMP TABLE tmp_event_documents (video_id text, content text, content_length int,
                    document_type text default 'transcript');
                CREATE TEMP TABLE tmp_int_meeting_copy__youtube (video_id text, main_id text, match_rule text,
                    match_score numeric);
                CREATE TEMP TABLE tmp_stg_bronze_platform_meeting (platform text, meeting_uid text, portal text,
                    video_clip_id text, meeting_date date);
                """
            )
            yield cursor
    finally:
        conn.close()


def _op(cur, day: date = OP, video: str | None = VIDEO, title: str = "Council talks", url: str | None = None, mid="m1"):
    cur.execute("INSERT INTO tmp_stg_openpublica__meetings (meeting_id, title, meeting_date, video_id, video_url) "
                "VALUES (%s,%s,%s,%s,%s)", (mid, title, day, video, url))


def _title(cur, title: str, video: str = VIDEO):
    cur.execute("INSERT INTO tmp_stg_youtube__event VALUES (%s,%s)", (video, title))


def _said(cur, day: date):
    cur.execute("INSERT INTO tmp_int_openpublica_meeting__spoken_date VALUES ('m1',%s,null)", (day,))


def _served(cur) -> tuple[date, str, str]:
    cur.execute("SELECT meeting_date, meeting_date_source, meeting_date_confidence, openpublica_meeting_date "
                f"FROM ({_model('meeting_openpublica')}) AS m")
    ((day, source, confidence, theirs),) = cur.fetchall()
    assert theirs == OP
    return day, source, confidence


@pytest.mark.parametrize("title", ["Testville City Council Meeting - Oct 27, 2026", "Council 10/27/26", "2026-10-27 Council"])
def test_the_recordings_own_title_wins(cur, title):
    _op(cur)
    _title(cur, title)
    assert _served(cur) == (date(2026, 10, 27), "recording_title", "high")


def test_a_video_id_in_the_archive_file_name_and_the_archive_title_work_too(cur):
    _op(cur, video=None, url=f"https://archive.org/download/op-item/{VIDEO}.mp4")
    cur.execute("INSERT INTO tmp_stg_bronze_internet_archive_item VALUES (%s,'Council - October 27th, 2026','City of Testville')", (VIDEO,))
    assert _served(cur)[:2] == (date(2026, 10, 27), "recording_title")


def test_the_last_meetings_date_read_out_does_not_beat_the_title(cur):
    _op(cur)
    _title(cur, "Council - November 2, 2026")
    _said(cur, date(2026, 10, 19))
    assert _served(cur)[:2] == (date(2026, 11, 2), "recording_title")


def test_open_publica_and_the_words_agree_against_a_mistyped_title(cur):
    _op(cur)
    _title(cur, "Council - October 3, 2026")
    _said(cur, OP)
    assert _served(cur) == (OP, "openpublica", "high")


def test_a_title_that_gives_open_publicas_day_settles_it(cur):
    _op(cur)
    _title(cur, "Council - November 3, 2026")
    _said(cur, date(2026, 11, 2))
    assert _served(cur) == (OP, "openpublica", "high")


@pytest.mark.parametrize(
    "title",
    [
        "Council - October 20, 2026 and October 27, 2026",  # two dates
        "Council - November 3, 2025",  # a year typed wrong
        "Council - February 30, 2026",  # no such day
        "Council",
        f"Council - {(date.today() + timedelta(days=9)).isoformat()}",  # after today
        "Council talks",  # Open Publica's own title
    ],
)
def test_no_clear_date_changes_nothing(cur, title):
    _op(cur)
    _title(cur, title)
    assert _served(cur) == (OP, "openpublica", "low")


def test_a_title_open_publica_wrote_is_not_evidence(cur):
    _op(cur, title="Council talks budget, October 27, 2026")
    _title(cur, "Council talks budget, October 27, 2026")
    assert _served(cur) == (OP, "openpublica", "low")


# --- the copy found by its spoken words ---------------------------------------------------------------------------


def _speech(seed: int, words: int = 700) -> str:
    rng = random.Random(seed)
    return " ".join("".join(rng.choices("abcdefghijklmnoprstuvw", k=6)) for _ in range(words))


def _recorded(cur, source_id: str, day: date, text: str, title: str | None = "City Council Meeting"):
    cur.execute("INSERT INTO tmp_int_recorded_meeting (video_id, meeting_date, title) VALUES (%s,%s,%s)", (source_id, day, title))
    cur.execute("INSERT INTO tmp_event_documents (video_id, content, content_length) VALUES (%s,%s,%s)", (source_id, text, len(text)))


def _map(cur) -> dict[str, tuple[str, str, date]]:
    cur.execute(f"SELECT source_id, meeting_key, match_rule, meeting_date FROM ({_model('meeting_source_map')}) AS m")
    return {r[0]: r[1:] for r in cur.fetchall()}


@pytest.mark.parametrize("days", [5, -2])
def test_a_copy_found_by_its_words_takes_the_earlier_day(cur, days):
    _op(cur, video=None)
    _recorded(cur, "openpublica:m1", OP, _speech(1))
    _recorded(cur, OTHER, OP - timedelta(days=days), _speech(1))
    row = _map(cur)["openpublica:m1"]
    # A recording is posted after its meeting, never before.
    assert row == (OTHER, "transcript_overlap", min(OP, OP - timedelta(days=days)))


@pytest.mark.parametrize(("days", "served"), [(8, 8), (22, 22), (45, 45), (46, 0)])
def test_a_video_posted_weeks_late_takes_the_date_in_its_title(cur, days, served):
    posted = date(2026, 12, 20)
    held = posted - timedelta(days=days)
    _recorded(cur, OTHER, posted, _speech(1), title=f"City Council {held:%B} {held.day}, {held.year}")
    assert _map(cur)[OTHER] == (OTHER, "own", posted - timedelta(days=served))


@pytest.mark.parametrize(("days", "served"), [(30, 30), (60, 0)])
def test_the_same_video_posted_weeks_late_takes_open_publicas_day(cur, days, served):
    _op(cur, video=OTHER)
    _recorded(cur, "openpublica:m1", OP, _speech(1))
    _recorded(cur, OTHER, OP + timedelta(days=days), _speech(1))
    got = _map(cur)
    assert got["openpublica:m1"] == (OTHER, "same_recording", OP + timedelta(days=days - served))
    assert got[OTHER][2] == got["openpublica:m1"][2]


def test_a_date_in_the_copys_title_beats_open_publicas(cur):
    _op(cur, video=None)
    _recorded(cur, "openpublica:m1", OP, _speech(1))
    _recorded(cur, OTHER, date(2026, 11, 5), _speech(1), title="City Council 11/4/2026")
    assert _map(cur)["openpublica:m1"] == (OTHER, "transcript_overlap", date(2026, 11, 4))


def test_another_weeks_meeting_is_not_a_copy(cur):
    """The same opening every week, then other words."""
    opening = _speech(9, 60)
    _op(cur, video=None)
    _recorded(cur, "openpublica:m1", OP, f"{opening} {_speech(1)}")
    _recorded(cur, OTHER, OP - timedelta(days=7), f"{opening} {_speech(2)}")
    got = _map(cur)
    assert got["openpublica:m1"] == ("openpublica:m1", "own", OP)
    assert got[OTHER][0] == OTHER
