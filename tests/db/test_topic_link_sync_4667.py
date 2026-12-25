"""#4667: a topic link that left is removed together with the speaker rows and scan rows that point at it."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import jinja2
import psycopg2
import pytest

SYNC_SQL = Path(__file__).resolve().parents[2] / "dbt_project/macros/topic_link_sync.sql"
PLACE_TEST_SQL = (
    Path(__file__).resolve().parents[2] / "dbt_project/tests/assert_topic_link_place_matches_keyword_topic.sql"
)


def _render_place_test() -> str:
    raw = re.sub(r"\{#.*?#\}", "", PLACE_TEST_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    raw = re.sub(r"\{\{\s*config\(.*?\)\s*\}\}", "", raw, flags=re.DOTALL)
    return jinja2.Environment().from_string(raw).render(ref=lambda name: f"tmp_{name}")


class _This(str):
    database = "db"
    schema = "pg_temp"


def _render(missing: tuple[str, ...] = ()) -> str:
    raw = re.sub(r"\{#.*?#\}", "", SYNC_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    match = re.search(r"\{%\s*macro topic_link_sync\(\)\s*-?%\}(.*?)\{%-?\s*endmacro", raw, re.DOTALL)
    assert match is not None
    adapter = SimpleNamespace(
        get_relation=lambda database, schema, identifier: None if identifier in missing else f"tmp_{identifier}"
    )
    return jinja2.Environment().from_string(match.group(1)).render(
        this=_This("tmp_topic_transcript_link"), ref=lambda name: f"tmp_{name}", adapter=adapter
    )


SETUP = """
create temp table tmp_topic_transcript_link (
    topic_transcript_link_id text primary key, topic_id integer, video_id text,
    state_code text, jurisdiction_name text, n_keyword_hits integer, state text);
create temp table tmp_int_transcript_keyword_topic (
    topic_id text, video_id text, state_code text, jurisdiction_name text, n_phrase_hits integer);
create temp table tmp_int_transcript_place_correction (video_id text primary key, state_code text, state text);
create temp table tmp_meeting_passage_speaker (
    meeting_passage_speaker_id text primary key, video_id text,
    topic_transcript_link_id text references tmp_topic_transcript_link);
create temp table tmp_meeting_passage_speaker_scan (video_id text primary key, input_hash text);
"""

LINKS = """
insert into tmp_topic_transcript_link values
    ('keep', 1, 'v1', 'AL', 'Old name', 1), ('gone_spoken', 2, 'v1', 'AL', 'Northport', 1),
    ('gone_silent', 2, 'v2', 'AL', 'Northport', 1), ('keep_other', 1, 'v3', 'AL', 'Northport', 1);
insert into tmp_int_transcript_keyword_topic values
    ('1', 'v1', 'AL', 'Northport', 4), ('1', 'v3', 'AL', 'Northport', 1);
"""

SPEAKERS = """
insert into tmp_meeting_passage_speaker values
    ('s_keep', 'v1', 'keep'), ('s_gone', 'v1', 'gone_spoken'), ('s_other', 'v3', 'keep_other'),
    ('s_data_center', 'v4', null);
insert into tmp_meeting_passage_speaker_scan values ('v1', 'h'), ('v3', 'h'), ('v4', 'h');
"""


@pytest.fixture
def cur(seeded_db):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as c:
            c.execute(SETUP)
            yield c
    finally:
        conn.rollback()
        conn.close()


def _ids(cur, table: str, column: str) -> set[str]:
    cur.execute(f"select {column} from {table}")
    return {r[0] for r in cur.fetchall()}


def test_outdated_link_goes_with_its_speaker_row_and_only_that_one(cur):
    cur.execute(LINKS + SPEAKERS)
    cur.execute(_render())
    assert _ids(cur, "tmp_topic_transcript_link", "topic_transcript_link_id") == {"keep", "keep_other"}
    assert _ids(cur, "tmp_meeting_passage_speaker", "meeting_passage_speaker_id") == {
        "s_keep", "s_other", "s_data_center"
    }
    # v1 is read again by the next speaker build; the others are not.
    assert _ids(cur, "tmp_meeting_passage_speaker_scan", "video_id") == {"v3", "v4"}
    cur.execute(
        "select jurisdiction_name, n_keyword_hits from tmp_topic_transcript_link where topic_transcript_link_id = 'keep'"
    )
    assert cur.fetchone() == ("Northport", 4)


def test_safety_stop_keeps_the_speaker_rows_and_their_links(cur):
    cur.execute(
        """
        insert into tmp_topic_transcript_link
            select 'l' || i, 1, 'v' || i, 'AL', 'x', 1 from generate_series(1, 1002) i;
        insert into tmp_meeting_passage_speaker select 's' || i, 'v' || i, 'l' || i from generate_series(1, 1001) i;
        insert into tmp_meeting_passage_speaker_scan select 'v' || i, 'h' from generate_series(1, 1001) i;
        """
    )
    cur.execute(_render())
    assert len(_ids(cur, "tmp_meeting_passage_speaker", "meeting_passage_speaker_id")) == 1001
    assert len(_ids(cur, "tmp_meeting_passage_speaker_scan", "video_id")) == 1001
    # Only the link no speaker row points at goes.
    assert len(_ids(cur, "tmp_topic_transcript_link", "topic_transcript_link_id")) == 1001


def test_works_before_the_speaker_tables_exist(cur):
    cur.execute(LINKS)
    cur.execute(_render(missing=("meeting_passage_speaker", "meeting_passage_speaker_scan")))
    assert _ids(cur, "tmp_topic_transcript_link", "topic_transcript_link_id") == {"keep", "keep_other"}


def test_a_reviewed_state_brings_its_full_name(cur):
    """#5237: the state's name follows the corrected code; a link with no correction keeps its own."""
    cur.execute(LINKS)
    cur.execute("update tmp_topic_transcript_link set state = 'Illinois', state_code = 'IL' where video_id = 'v3'")
    cur.execute("update tmp_topic_transcript_link set state = 'Alabama' where video_id = 'v1'")
    cur.execute("update tmp_int_transcript_keyword_topic set state_code = 'IN' where video_id = 'v3'")
    cur.execute("insert into tmp_int_transcript_place_correction values ('v3', 'IN', 'Indiana')")
    cur.execute(_render())
    cur.execute("select video_id, state_code, state from tmp_topic_transcript_link order by 1")
    assert cur.fetchall() == [("v1", "AL", "Alabama"), ("v3", "IN", "Indiana")]


def test_place_matches_keyword_topic_respects_reviewed_state_5335(cur):
    """#5335: the singular test follows int_transcript_place_correction (#5237) while still catching real mismatches."""
    cur.execute(
        """
        create temp table tmp_event_documents (
            video_id text, document_type text, state_code text, jurisdiction_name text);
        insert into tmp_event_documents values
            ('v_ok', 'transcript', 'IL', 'Hammond'),
            ('v_stale_pc', 'transcript', 'IL', 'Hammond'),
            ('v_mismatch', 'transcript', 'GA', 'South Fulton');
        insert into tmp_int_transcript_place_correction values
            ('v_ok', 'IN', 'Indiana'),
            ('v_stale_pc', 'IN', 'Indiana');
        insert into tmp_int_transcript_keyword_topic values
            ('1', 'v_ok', 'IN', 'Hammond', 2),
            ('1', 'v_stale_pc', 'IL', 'Hammond', 2),
            ('1', 'v_mismatch', 'TN', 'South Fulton', 2);
        insert into tmp_topic_transcript_link values
            ('l_ok', 1, 'v_ok', 'IN', 'Hammond', 2, 'Indiana'),
            ('l_stale_pc', 1, 'v_stale_pc', 'IL', 'Hammond', 2, 'Illinois'),
            ('l_mismatch', 1, 'v_mismatch', 'TN', 'South Fulton', 2, 'Tennessee');
        """
    )
    cur.execute(_render_place_test())
    rows = {(r[1], r[4]) for r in cur.fetchall()}
    assert rows == {("v_stale_pc", "IN"), ("v_mismatch", "GA")}
