"""#5369: assert_data_center_mentions_include_localview_2931 accepts duplicate recordings covered by their twin."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

TEST_SQL = (
    Path(__file__).resolve().parents[2]
    / "dbt_project/tests/assert_data_center_mentions_include_localview_2931.sql"
)


def _render_test() -> str:
    raw = re.sub(r"\{\{\s*config\(.*?\)\s*\}\}", "", TEST_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    raw = raw.replace(
        "intermediate.int_localview_youtube_video_channels",
        "tmp_int_localview_youtube_video_channels",
    )
    return jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}",
        source=lambda _schema, table: f"tmp_{table}",
    )


SETUP = """
create temp table tmp_int_recorded_meeting (video_id text, title text, state_code text);
create temp table tmp_int_data_center_transcript__passage (video_id text, passage_text text);
create temp table tmp_bronze_event_youtube (video_id text);
create temp table tmp_int_school_board_recording (video_id text);
create temp table tmp_int_not_a_meeting_recording (video_id text);
create temp table tmp_int_localview_youtube_video_channels (video_id text, channel_id text);
create temp table tmp_int_youtube_gated_channel (channel_id text);
create temp table tmp_data_center_meeting_mention (video_id text);
create temp table tmp_int_meeting_copy__youtube_direct (video_id text, other_id text, is_shorter boolean);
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


def test_localview_data_center_test_accepts_deduplicated_twin_5369(cur):
    cur.execute(
        """
        insert into tmp_int_recorded_meeting values
            ('v_direct', 'Direct Meeting', 'IN'),
            ('v_copy_kept_twin', 'Duplicate Copy', 'OK'),
            ('v_copy_both_missing', 'Missing Pair', 'NV'),
            ('v_unpaired_missing', 'Unpaired Missing', 'IL');
        insert into tmp_int_data_center_transcript__passage values
            ('v_direct', 'proposed data center'),
            ('v_copy_kept_twin', 'proposed data center'),
            ('v_copy_both_missing', 'proposed data center'),
            ('v_unpaired_missing', 'proposed data center');
        insert into tmp_data_center_meeting_mention values
            ('v_direct'),
            ('v_twin_in_dc');
        insert into tmp_int_meeting_copy__youtube_direct values
            ('v_copy_kept_twin', 'v_twin_in_dc', true),
            ('v_twin_in_dc', 'v_copy_kept_twin', false),
            ('v_copy_both_missing', 'v_twin_missing', true),
            ('v_twin_missing', 'v_copy_both_missing', false);
        """
    )
    cur.execute(_render_test())
    assert {r[0] for r in cur.fetchall()} == {"v_copy_both_missing", "v_unpaired_missing"}
