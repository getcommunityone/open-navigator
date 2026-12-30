"""#5700: archive.org meetings, the rendered dbt models on a real Postgres (tests/db/conftest.py).

Which items are meetings of a town, on what day, and whose words reach event_documents. Every place, title and id is made up.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
MODELS = {"meeting_internet_archive": "marts", "int_event_documents__source": "intermediate",
          "stg_internet_archive__transcript": "staging"}
MACROS = ("date_in_title", "unsafe_listing_pattern")
UPLOADED = date(2026, 10, 30)
WORDS = '[{"text": "call to order", "start": 0, "duration": 2}]'


def _model(name: str) -> str:
    env = jinja2.Environment()
    context = {
        "config": lambda **_k: "",
        "ref": lambda other: f"({_model(other)})" if other in MODELS else f"tmp_{other}",
        "source": lambda _schema, table: f"tmp_{table}",
        "canadian_location_regex": lambda: ", ON$",
    }
    for macro in MACROS:
        module = env.from_string((DBT / f"macros/{macro}.sql").read_text(encoding="utf-8")).make_module(context)
        context[macro] = getattr(module, macro)
    return env.from_string((DBT / f"models/{MODELS[name]}/{name}.sql").read_text(encoding="utf-8")).render(**context)


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SET jit = off;
                CREATE TEMP TABLE tmp_int_internet_archive_meeting (identifier text, source_url text, title text, creator text,
                    youtube_video_id text, in_meeting_video_jurisdiction boolean default false, fetched_at timestamptz default now(),
                    meeting_date date, jurisdiction_id text, match_method text, is_government_meeting boolean default true);
                CREATE TEMP TABLE tmp_int_internet_archive__meeting_place (identifier text, jurisdiction_id text, match_method text);
                CREATE TEMP TABLE tmp_int_internet_archive__meeting_title (identifier text);
                CREATE TEMP TABLE tmp_bronze_internet_archive_item (identifier text, subjects text[]);
                CREATE TEMP TABLE tmp_bronze_internet_archive_transcript (identifier text, transcript_text text, segments jsonb,
                    language text, fetched_at timestamptz default now(), status text default 'ok');
                CREATE TEMP TABLE tmp_jurisdictions (jurisdiction_id text, name text, jurisdiction_type text, state_code text,
                    state_name text);
                INSERT INTO tmp_jurisdictions VALUES ('testville_1','Testville','city','ZZ','Zedland'),
                    ('zed_2','Zed County','county','ZZ','Zedland');
                CREATE TEMP TABLE tmp_int_jurisdictions AS SELECT * FROM tmp_jurisdictions;
                CREATE TEMP TABLE tmp_events_text_search (event_id bigint, video_id text, raw_text text, segments jsonb,
                    language text, is_auto_generated boolean, transcript_source text, created_at timestamp);
                CREATE TEMP TABLE tmp_int_youtube_gated_video (video_id text);
                CREATE TEMP TABLE tmp_stg_civicsearch__event (vid_id text, location text);
                CREATE TEMP TABLE tmp_event_youtube_with_jurisdiction (video_id text, title text, event_date date,
                    jurisdiction_name text, jurisdiction_type text, state_code text, state text, city text, video_url text);
                CREATE TEMP TABLE tmp_bronze_events_localview (datasource_id text, title text, event_date date,
                    jurisdiction_name text, jurisdiction_type text, state_code text, state text, city text, video_url text);
                CREATE TEMP TABLE tmp_int_youtube__attribution_override (video_id text, jurisdiction_name text,
                    jurisdiction_type text, state_code text, state text, city text);
                CREATE TEMP TABLE tmp_event (event_id bigint, event_title text, event_date date, jurisdiction_name text,
                    jurisdiction_type text, state_code text, state text, city text, video_url text);
                CREATE TEMP TABLE tmp_stg_bronze_platform_meeting_caption (platform text, meeting_uid text, raw_text text,
                    segments jsonb, language text, caption_source text, fetched_at timestamptz, platform_meeting_id text);
                CREATE TEMP TABLE tmp_stg_bronze_platform_meeting (platform_meeting_id text, title text, meeting_date date,
                    state_code text, state text, video_url text, jurisdiction_id text);
                CREATE TEMP TABLE tmp_stg_openpublica__transcript (meeting_id text, transcript_text text, segments jsonb,
                    fetched_at timestamptz);
                CREATE TEMP TABLE tmp_meeting_openpublica (meeting_id text, title text, meeting_date date, jurisdiction_name text,
                    jurisdiction_type text, state_code text, state_name text, openpublica_url text, in_our_archive boolean,
                    video_id text);
                """
            )
            yield cursor
    finally:
        conn.close()


def _item(cur, title: str = "City Council", *, uploaded: date = UPLOADED, creator: str = "Example TV", youtube: str | None = None,
          place: str | None = "testville_1", meeting_title: bool = True, words: bool = True, seed: str | None = None,
          method: str | None = None) -> None:
    cur.execute(
        "INSERT INTO tmp_int_internet_archive_meeting (identifier, source_url, title, creator, youtube_video_id, meeting_date, "
        "jurisdiction_id, match_method) VALUES ('item1','https://archive.org/details/item1',%s,%s,%s,%s,%s,%s)",
        (title, creator, youtube, uploaded, seed, method),
    )
    cur.execute("INSERT INTO tmp_bronze_internet_archive_item VALUES ('item1', null)")
    if place:
        cur.execute("INSERT INTO tmp_int_internet_archive__meeting_place VALUES ('item1',%s,'title')", (place,))
    if meeting_title:
        cur.execute("INSERT INTO tmp_int_internet_archive__meeting_title VALUES ('item1')")
    if words:
        cur.execute("INSERT INTO tmp_bronze_internet_archive_transcript VALUES ('item1','call to order',%s)", (WORDS,))


def _rows(cur, model: str, columns: str) -> list[tuple]:
    cur.execute(f"SELECT {columns} FROM ({_model(model)}) AS m")
    return cur.fetchall()


def _day(cur) -> tuple:
    return _rows(cur, "meeting_internet_archive", "meeting_date, meeting_date_source")[0]


def test_the_titles_date_beats_the_upload_day(cur):
    _item(cur, "City Council - October 27, 2026")
    assert _day(cur) == (date(2026, 10, 27), "title")


def test_no_date_in_the_title_leaves_the_items_own(cur):
    _item(cur)
    assert _day(cur) == (UPLOADED, "item")


def test_a_year_typed_wrong_is_not_used(cur):
    _item(cur, "City Council - October 27, 2025")
    assert _day(cur) == (UPLOADED, "item")


def test_an_old_meeting_posted_years_later_keeps_its_own_day(cur):
    _item(cur, "City Council - March 9, 2012")
    assert _day(cur) == (date(2012, 3, 9), "title")


def test_a_title_date_still_to_come_is_not_used(cur):
    ahead = date.today() + timedelta(days=20)
    _item(cur, f"City Council - {ahead:%B} {ahead.day}, {ahead.year}")
    assert _day(cur) == (UPLOADED, "item")


def test_the_video_we_already_place_keeps_its_place(cur):
    _item(cur, youtube="abcdefghijk", seed="zed_2", method="youtube_id")
    assert _rows(cur, "meeting_internet_archive", "jurisdiction_id, match_method") == [("zed_2", "youtube_id")]


@pytest.mark.parametrize("bad", [
    {"title": "City Council awards night"},
    {"title": "City Council XXX"},
    {"creator": "Adults Only Videos"},
    {"place": None},
])
def test_a_ceremony_an_unsafe_listing_or_an_item_with_no_place_is_not_listed(cur, bad):
    _item(cur, **bad)
    assert _rows(cur, "meeting_internet_archive", "identifier") == []


def test_its_words_are_served_under_its_own_id(cur):
    _item(cur, "City Council - October 27, 2026")
    assert _rows(cur, "int_event_documents__source", "video_id, transcript_source, event_date, jurisdiction_name, state_code, city, video_url") == [
        ("ia:item1", "internet_archive", date(2026, 10, 27), "Testville", "ZZ", "Testville", "https://archive.org/details/item1")
    ]


def test_a_countys_meeting_names_no_city(cur):
    _item(cur, place="zed_2")
    assert _rows(cur, "int_event_documents__source", "jurisdiction_name, city") == [("Zed County", None)]


def test_a_school_or_candidate_title_has_no_words_served(cur):
    """int_internet_archive__meeting_title leaves those titles out (minors; we take no side)."""
    _item(cur, "School Board", meeting_title=False)
    assert _rows(cur, "int_event_documents__source", "video_id") == []


def test_a_recording_whose_youtube_words_we_hold_counts_once(cur):
    _item(cur, youtube="abcdefghijk")
    cur.execute("INSERT INTO tmp_events_text_search (video_id, raw_text) VALUES ('abcdefghijk','call to order')")
    assert _rows(cur, "int_event_documents__source", "video_id") == [("abcdefghijk",)]


def test_an_item_with_no_words_is_listed_without_a_transcript(cur):
    _item(cur, words=False)
    assert _rows(cur, "meeting_internet_archive", "has_transcript") == [(False,)]
    assert _rows(cur, "int_event_documents__source", "video_id") == []
