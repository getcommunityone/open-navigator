"""The batch jobs page's speaker step and archive.org transcripts (#5706) on a real Postgres (tests/db/conftest.py).

Each test gets an empty database of its own in the throwaway cluster. Every id, place and answer here is made up.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import psycopg2
import pytest

from api.batch_jobs import batch_job_db as db
from ingestion.youtube import vidnavigator_speakers as vn

pytestmark = pytest.mark.db

VIDEO, OTHER, LONE = "Abc_123-xyz", "Def_456-uvw", "Ghi_789-rst"
_number = itertools.count(1)

TABLES = {
    "bronze.bronze_meeting_pass2_turn": "video_id text, turn int, loaded_at timestamptz",
    "bronze.bronze_openpublica_transcript": "meeting_id text, status text, segment_count int, fetched_at timestamptz",
    "bronze.bronze_openpublica_speaker_name": "meeting_id text, speaker_number int, extracted_at timestamptz",
    "bronze.bronze_event_youtube_transcript": """video_id text, transcript_source text, created_at timestamptz,
        last_updated timestamptz""",
    "bronze.bronze_event_youtube": "video_id text, state_code text, jurisdiction_id text",
    "bronze.bronze_events_localview": "datasource_id text, state_code text",
    "bronze.bronze_openpublica_meeting": "meeting_id text, government_id text, video_id text",
    "gold.openpublica_jurisdiction_crosswalk": "government_id text, state_code text, jurisdiction_id text",
    "bronze.bronze_internet_archive_transcript": "identifier text, status text, fetched_at timestamptz",
    "public.meeting_internet_archive": "identifier text, jurisdiction_id text, youtube_video_id text",
    "public.meeting_source_map": "source_id text, meeting_key text, state_code text, jurisdiction_id text",
    "public.meeting_reading": "video_id text, state_code text, jurisdiction_id text",
    "public.jurisdictions": "jurisdiction_id text, state_code text",
}
ROWS = {
    "bronze.bronze_meeting_pass2_turn": f"""('{VIDEO}', 1, now()), ('{VIDEO}', 2, now()),
        ('{OTHER}', 1, now() - interval '3 days')""",
    "bronze.bronze_openpublica_transcript": """('m1', 'ok', 40, now() - interval '5 days'),
        ('m2', 'ok', 12, now() - interval '5 days'), ('m3', 'ok', 0, now()), ('m4', 'failed', 9, now())""",
    "bronze.bronze_openpublica_speaker_name": """('m1', 0, now() - interval '4 days'),
        ('m1', 3, now() - interval '4 days')""",
    "public.meeting_source_map": f"""('{VIDEO}', 'k1', 'AL', 'town_1'), ('openpublica:m1', 'k1', 'AL', 'town_1'),
        ('openpublica:m2', 'k2', 'GA', 'town_2')""",
    "public.meeting_reading": f"('{OTHER}', 'GA', 'town_2')",
}


@pytest.fixture
def new_db(seeded_db: str):
    """Make a database without the named tables, and connect to it."""
    opened = []

    def make(*without: str):
        name = f"speakers_{next(_number)}"
        admin = psycopg2.connect(seeded_db)
        admin.autocommit = True
        with admin.cursor() as cur:
            cur.execute(f"CREATE DATABASE {name}")
        admin.close()
        conn = psycopg2.connect(seeded_db.replace("/postgres?", f"/{name}?"))
        opened.append(conn)
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA bronze; CREATE SCHEMA gold")
            for table, columns in TABLES.items():
                if table in without:
                    continue
                cur.execute(f"CREATE TABLE {table} ({columns})")
                if table in ROWS:
                    cur.execute(f"INSERT INTO {table} VALUES {ROWS[table]}")
        conn.commit()
        return conn

    db._slow_counts_cache.clear()
    yield make
    db._slow_counts_cache.clear()
    for conn in opened:
        conn.close()


def _answer(folder: Path, video_id: str, speakers: list | None, status: str = "completed") -> None:
    result = {} if speakers is None else {"speakers": speakers, "people_only_mentioned": []}
    data = {"task_status": status, "result": result, "evidence": {"a": 1}, "video_info": {"title": "Council"},
            "completed_at": "2026-12-17T07:10:00Z"}
    (folder / f"{video_id}.json").write_text(json.dumps({"status": "ok", "data": data}))


def test_a_meeting_two_sources_labelled_counts_once(new_db: Callable):
    got = db._diarized_by_state(new_db(), None, None)
    # k1 has Gemini's and Open Publica's labels; the other video is Georgia's by its reading
    assert got["AL"]["done"] == 1
    assert {k: v["done"] for k, v in got["AL"]["sources"].items()} == {
        "gemini": 1, "openpublica_labels": 1, "openpublica_names": 1,
    }
    assert got["GA"]["done"] == 2 and got["GA"]["sources"]["gemini"]["done"] == 1
    # A meeting is new once, when its first label comes: k1's came five days ago, though Gemini's came today.
    assert got["AL"]["added_24h"] == 0 and got["AL"]["sources"]["gemini"]["added_24h"] == 1


def test_a_missing_table_leaves_out_its_own_line_only(new_db: Callable):
    conn = new_db("bronze.bronze_openpublica_speaker_name", "public.meeting_source_map")
    got = db._diarized_by_state(conn, None, None)
    assert sum(r["done"] for r in got.values()) == 4  # no map: each source's id is a meeting of its own
    assert set(got["??"]["sources"]) == {"gemini", "openpublica_labels"}


def test_the_filter_scopes_the_speaker_step(new_db: Callable):
    conn = new_db()
    got = db._diarized_by_state(conn, ["town_2"], None)
    assert set(got) == {"GA"} and got["GA"]["done"] == 2
    assert set(db._diarized_by_state(conn, None, ["AL"])) == {"AL"}


def test_vidnavigator_answers_are_landed_whole_and_counted(new_db: Callable, tmp_path: Path):
    conn = new_db()
    _answer(tmp_path, VIDEO, [{"name": "A. Speaker", "role": "official"}])
    _answer(tmp_path, LONE, [{"name": "B. Speaker", "role": "resident"}, {"name": "", "role": "staff"}])
    _answer(tmp_path, OTHER, None)
    _answer(tmp_path, "Jkl_012-mno", [], status="processing")
    (tmp_path / f"{OTHER}.empty.json").write_text("{}")
    (tmp_path / "list.json").write_text("[]")
    (tmp_path / "Bad_file-id.json").write_text("not json")
    assert vn.load(conn, tmp_path) == 3
    with conn.cursor() as cur:  # a video we hold no transcript of is placed by its archive.org copy
        cur.execute("INSERT INTO public.jurisdictions VALUES ('town_3', 'OH')")
        cur.execute("INSERT INTO public.meeting_internet_archive VALUES ('council-c', 'town_3', %s)", (LONE,))
    assert vn.load(conn, tmp_path) == 3  # a second load changes nothing
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT video_id, speaker_count, completed_at, result -> 'speakers' -> 0 ->> 'role' FROM {vn.TABLE} ORDER BY 1"
        )
        rows = cur.fetchall()
    assert [r[:2] for r in rows] == [(VIDEO, 1), (OTHER, 0), (LONE, 2)]
    assert rows[0][2] == datetime(2026, 12, 17, 7, 10, tzinfo=UTC) and rows[0][3] == "official"

    got = db._diarized_by_state(conn, None, None)
    assert got["AL"]["done"] == 1 and got["AL"]["sources"]["vidnavigator"]["done"] == 1
    one = {"done": 1, "added_24h": 0, "last_at": "2026-12-17T07:10:00+00:00"}
    assert got["OH"] == {**one, "sources": {"vidnavigator": {**one, "asked": 1}}}
    # asked about, nobody named: in the line's total, not in any count of meetings with speakers
    assert got["GA"]["done"] == 2
    assert got["GA"]["sources"]["vidnavigator"] == {**one, "done": 0, "asked": 1}


def test_each_line_is_out_of_what_that_source_could_cover(new_db: Callable, tmp_path: Path):
    conn = new_db()
    _answer(tmp_path, VIDEO, [{"name": "A. Speaker"}])
    vn.load(conn, tmp_path)
    diar = db._diarized_by_state(conn, None, None)["AL"]
    lines = db._speaker_sources(diar, {"youtube": 6, "localview": 3, "openpublica": 1})
    assert [(line["key"], line["done"], line["total"], line["schedule"]) for line in lines] == [
        ("gemini", 1, 9, "nightly"), ("openpublica_labels", 1, 1, "nightly"), ("openpublica_names", 1, 1, "nightly"),
        ("vidnavigator", 1, 1, "one_run"),
    ]
    assert "A. Speaker" not in json.dumps(lines)


def test_archive_org_transcripts_are_a_source_and_skip_a_video_we_hold(new_db: Callable):
    conn = new_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.bronze_event_youtube_transcript VALUES (%(v)s, 'youtube', now(), now());
            INSERT INTO bronze.bronze_event_youtube VALUES (%(v)s, 'AL', 'town_1');
            INSERT INTO public.jurisdictions VALUES ('town_1', 'AL');
            INSERT INTO public.meeting_internet_archive VALUES
                ('council-a', 'town_1', NULL), ('council-b', 'town_1', %(v)s);
            INSERT INTO bronze.bronze_internet_archive_transcript VALUES
                ('council-a', 'ok', now()), ('council-b', 'ok', now()), ('some-channel-' || %(v)s, 'ok', now()),
                ('no-town-yet', 'ok', now()), ('no-words', 'empty', now());
            """,
            {"v": VIDEO},
        )
    conn.commit()
    got = db._held_transcripts_by_state(conn, None, None)
    assert got["AL"]["youtube"] == 1 and got["AL"]["internet_archive"] == 1
    assert got["??"]["internet_archive"] == 1
    added = db._stage_added_24h_all(conn)
    assert added["transcripts_internet_archive"] == 2 and added["transcripts"] == 3
