"""#5743: the statement that picks Reels minutes for the paid Jev screen, run on a throwaway Postgres (``seeded_db``).

The tables are where the warehouse has them (``intermediate``, ``staging``, ``public``), so a wrong schema fails here. The
recordings are the ones the unit test of int_reel_topic_clip uses, one per safety rule, so what may never be a clip is
never sent to Jev either. Every place, person and address in them is made up.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import psycopg2
import pytest
import yaml
from llm.typesafe import screen_reel_minutes as srm
from psycopg2.extras import RealDictCursor

pytestmark = pytest.mark.db

SCHEMA_YML = Path(__file__).resolve().parents[2] / "dbt_project/models/intermediate/_schema_int_reel_topic_clip.yml"
FIXTURE = "int_reel_topic_clip_holds_out_unsafe_moments_5698"
TEST_DB = "screen_reel_minutes_5743_test"

DDL = """
CREATE SCHEMA bronze; CREATE SCHEMA staging; CREATE SCHEMA intermediate;
CREATE TABLE intermediate.int_topic_busiest_minute (video_id text, topic_id int, event_document_id bigint, n_mentions int,
    matched_phrases text[], start_seconds numeric(12, 3), end_seconds numeric(12, 3), minute_text text);
CREATE TABLE intermediate.int_school_board_recording (video_id text);
CREATE TABLE intermediate.int_not_a_meeting_recording (video_id text);
CREATE TABLE public.student_event_video (video_id text);
CREATE TABLE public.topic_transcript_link (video_id text, topic_id int, event_title text, event_date date);
CREATE TABLE public.civicsearch_topic (topic_id int, name text);
CREATE TABLE public.meeting_video_jurisdiction (video_id text, jurisdiction_id text);
CREATE TABLE public.meeting_openpublica (meeting_id text, jurisdiction_id text, body_name text, title text);
CREATE TABLE public.jurisdictions (jurisdiction_id text, name text, jurisdiction_type text);
CREATE TABLE public.meeting_body_type (video_id text, body_type text, body_name text, jurisdiction_name text);
CREATE TABLE public.event_documents (event_document_id bigint, segments jsonb);
CREATE TABLE staging.stg_openpublica__transcript (meeting_id text, segments jsonb);
INSERT INTO public.civicsearch_topic SELECT i, 'Topic ' || i FROM generate_series(100001, 100020) i;
"""
FROM_FIXTURE = (
    "intermediate.int_school_board_recording",
    "intermediate.int_not_a_meeting_recording",
    "public.student_event_video",
    "public.topic_transcript_link",
    "public.meeting_video_jurisdiction",
    "public.meeting_openpublica",
    "public.jurisdictions",
    "public.meeting_body_type",
)
# The recordings no safety or kind rule leaves out. The clip model drops some of them later as copies or repeats.
SAFE = {
    "keep0000001",
    "keep0000002",
    "keep0000003",
    "keep0000004",
    "keep9999999",
    "few00000001",
    "twophrases1",
    "copyvideo01",
    "zkeep000001",
    "openpublica:opkeep1",
    "openpublica:opmsm01",
    "openpublica:opmir01",
    "openpublica:opdup01",
    "openpublica:oporig1",  # the clip model drops it later, for the city portal's own copy (#5988)
}
AROUND = "my name is pat and i live at oak street"  # said just outside the clip: neither read nor sent


@pytest.fixture(scope="module")
def empty_db(seeded_db: str) -> str:
    """A database of its own, as seed.sql has some of these tables in another shape. It goes when the cluster goes."""
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    admin.cursor().execute(f"CREATE DATABASE {TEST_DB} TEMPLATE template0")
    admin.close()
    return seeded_db.replace("/postgres?", f"/{TEST_DB}?")


@pytest.fixture()
def cur(empty_db: str) -> Iterator[Any]:
    """The clip model's own fixture, with every topic said three times: the minutes Jev is asked about."""
    unit_tests = yaml.safe_load(SCHEMA_YML.read_text(encoding="utf-8"))["unit_tests"]
    given = next(t["given"] for t in unit_tests if t["name"] == FIXTURE)
    rows = {g["input"].split("'")[1]: g["rows"] for g in given}
    conn = psycopg2.connect(empty_db)
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as c:
            c.execute(DDL)
            for table in FROM_FIXTURE:
                c.execute(
                    f"INSERT INTO {table} SELECT * FROM jsonb_populate_recordset(NULL::{table}, %s::jsonb)",
                    [json.dumps(rows[table.split(".")[1]])],
                )
            c.execute(
                "INSERT INTO intermediate.int_topic_busiest_minute "
                "SELECT video_id, topic_id, row_number() OVER (), 3, matched_phrases, start_seconds, end_seconds, minute_text "
                f"FROM ({rows['int_topic_busiest_minute']}) f"
            )
            yield c
    finally:
        conn.close()  # never committed, so the next test starts empty


def _select(cur: Any, **kw: Any) -> list[dict[str, Any]]:
    cur.execute(*srm.select_sql(**{"since": "2025-01-01", "limit": 500, "table_exists": False, **kw}))
    return cur.fetchall()


def _move_words_to_captions(cur: Any) -> None:
    """Make every row one from before minute_text was kept from two mentions: null, and the words only in the captions."""
    cur.execute("SELECT * FROM intermediate.int_topic_busiest_minute")
    for m in cur.fetchall():
        first, rest = m["minute_text"].split(" ", 1)
        start, end = float(m["start_seconds"]), float(m["end_seconds"])
        captions = json.dumps(
            [
                {"start": start - 6.01, "text": AROUND},
                {"start": start - 6, "text": f"{first} \n"},
                {"start": start, "text": None},
                {"start": end, "text": rest},
                {"start": end + 0.01, "text": AROUND},
            ]
        )
        if m["video_id"].startswith("openpublica:"):
            cur.execute("INSERT INTO public.event_documents VALUES (%s, NULL)", [m["event_document_id"]])
            cur.execute(
                "INSERT INTO staging.stg_openpublica__transcript VALUES (%s, %s)", [m["video_id"].split(":")[1], captions]
            )
        else:
            cur.execute("INSERT INTO public.event_documents VALUES (%s, %s)", [m["event_document_id"], captions])
    cur.execute("UPDATE intermediate.int_topic_busiest_minute SET minute_text = NULL")


@pytest.mark.parametrize("words", ["kept", "only in the captions"])
def test_what_can_never_be_a_clip_is_never_sent_to_jev(cur: Any, words: str) -> None:
    cur.execute("SELECT video_id, topic_id, minute_text FROM intermediate.int_topic_busiest_minute")
    said = {(r["video_id"], r["topic_id"]): r["minute_text"] for r in cur.fetchall()}
    if words == "only in the captions":
        _move_words_to_captions(cur)

    picked = _select(cur)

    assert {r["video_id"] for r in picked} == SAFE
    assert len(picked) == len(SAFE) + 2  # keep0000001 is read for three topics
    for r in picked:
        assert srm.resolve_minute_text(r) == said[r["video_id"], r["topic_id"]]
    assert "segments" not in picked[0]  # the whole transcript stays in the database


def test_every_mode_runs_and_nothing_is_asked_twice(cur: Any) -> None:
    cur.execute("UPDATE intermediate.int_topic_busiest_minute SET n_mentions = 4 WHERE video_id = 'twophrases1'")
    cur.execute("UPDATE intermediate.int_topic_busiest_minute SET n_mentions = 5 WHERE video_id = 'keep0000002'")
    # most mentions, then newest; a minute said five times needs no Jev
    assert [r["video_id"] for r in _select(cur, limit=3)] == ["twophrases1", "keep9999999", "copyvideo01"]

    cur.execute(srm.CREATE_SQL)
    answer = {
        "topic_id": 100001,
        "start_seconds": 100,
        "about_topic_p": 0.9,
        "model": "m",
        "screened_at": "2026-12-31",
    }
    cur.execute(srm.UPSERT_SQL, {**answer, "video_id": "twophrases1", "question_version": srm.QUESTION_VERSION})
    cur.execute(srm.UPSERT_SQL, {**answer, "video_id": "few00000001", "question_version": "older wording"})
    assert {r["video_id"] for r in _select(cur, table_exists=True)} == SAFE - {"keep0000002", "twophrases1"}

    for table_exists in (False, True):
        draw = [r["video_id"] for r in _select(cur, sample=5, seed=7, table_exists=table_exists)]
        assert len(draw) == 5 and set(draw) <= SAFE
        assert draw == [r["video_id"] for r in _select(cur, sample=5, seed=7, table_exists=table_exists)]
