"""#3003: data_center_public_comment serves an opaque speaker_id, never a resident's name, and still counts people.

The mart's own SQL (and its speaker_display_name macro) runs on synthetic rows; the API's MENTION_SPEAKER_SQL then
counts speakers on the result, so two people both shown as "John S." still count as two.
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

from api.routes.data_centers import MENTION_SPEAKER_SQL

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/data_center_public_comment.sql"
MACRO_SQL = REPO_ROOT / "dbt_project/macros/speaker_display_name.sql"
SIDE_SQL = REPO_ROOT / "dbt_project/macros/data_center_side_on_centers.sql"
TERMS_SQL = REPO_ROOT / "dbt_project/macros/data_center_terms.sql"

SLUG = re.compile(r"^[a-z]+_[a-z]+")
# Columns holding fixed codes from accepted_values (data_center_item, transcript_match): snake_case, never a name.
CODE_COLUMNS = {"match_basis", "stance_bucket", "start_basis"}
QUOTE_SMITH = "We do not want this data center next to the school."
QUOTE_STEVENS = "The water use of this data center worries every farmer here."


def _render() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([^)]*\)\s*\}\}", "", raw)
    tables = {
        "int_data_center__public_comment": "tmp_int_dc_comment",
        "data_center_meeting_position": "tmp_dc_position",
        "int_data_center__public_comment_moment": "tmp_dc_moment",
    }
    env = jinja2.Environment()
    macros = "\n".join(
        p.read_text(encoding="utf-8") for p in (TERMS_SQL, SIDE_SQL, MACRO_SQL)
    )
    return env.from_string(macros + raw).render(ref=lambda name: tables[name])


def _seed(cur) -> None:
    cur.execute(
        "CREATE TEMP TABLE tmp_int_dc_comment (public_comment_id text, event_meeting_id int, event_decision_id text,"
        " decision_headline text, match_basis text, speaker_id text, speaker_role text, stance_bucket text,"
        " stance_evidence text, is_counted boolean, timestamp_start_seconds numeric)"
    )
    cur.execute(
        "INSERT INTO tmp_int_dc_comment VALUES"
        " ('pc1', 1, null, 'Rezoning for a data center', 'data_center_item', 'john_smith_resident', 'Resident',"
        "  'against', %s, true, 12.0),"
        " ('pc2', 1, null, 'Rezoning for a data center', 'data_center_item', 'john_stevens_resident', 'Resident',"
        "  'against', %s, true, 80.0)",
        (QUOTE_SMITH, QUOTE_STEVENS),
    )
    cur.execute(
        "CREATE TEMP TABLE tmp_dc_position (data_center_meeting_position_id text, event_meeting_id int, video_id text,"
        " meeting_date date, jurisdiction_name text, state_code text, state text)"
    )
    cur.execute(
        "INSERT INTO tmp_dc_position VALUES ('pos1', 1, 'vid1', '2026-11-01', 'Testville', 'AZ', 'Arizona')"
    )
    cur.execute(
        "CREATE TEMP TABLE tmp_dc_moment (public_comment_id text, video_id text, transcript_start_seconds numeric)"
    )


@pytest.mark.db
def test_served_speaker_id_is_opaque_and_counts_people(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _seed(cur)
            cur.execute("CREATE TEMP TABLE data_center_public_comment AS " + _render())
            cur.execute(
                "SELECT * FROM data_center_public_comment ORDER BY public_comment_id"
            )
            cols = [d.name for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]

            assert [r["speaker_display_name"] for r in rows] == ["John S.", "John S."]
            for row in rows:
                for col, val in row.items():
                    if isinstance(val, str) and col not in CODE_COLUMNS:
                        assert not SLUG.match(val), f"{col} serves a name slug: {val!r}"
                        assert (
                            "smith" not in val.lower() and "stevens" not in val.lower()
                        ), f"{col} serves a surname"
            assert len({r["speaker_id"] for r in rows}) == 2  # two people, two keys
            assert all(re.fullmatch(r"[0-9a-f]{32}", r["speaker_id"]) for r in rows)

            # The API's passage card: one passage quoting both people counts 2 speakers, so no single name is shown.
            cur.execute(
                "CREATE TEMP TABLE data_center_meeting_mention (data_center_meeting_mention_id text, video_id text,"
                " evidence text)"
            )
            cur.execute(
                "INSERT INTO data_center_meeting_mention VALUES ('m1', 'vid1', %s), ('m2', 'vid1', %s)",
                (f"<mark>{QUOTE_SMITH}</mark> {QUOTE_STEVENS}", f"Then: {QUOTE_SMITH}"),
            )
            cur.execute(MENTION_SPEAKER_SQL.replace("$1", "%s"), (["m1", "m2"],))
            speakers = {r[0]: r[3] for r in cur.fetchall()}
        assert speakers == {"m1": 2, "m2": 1}
    finally:
        conn.close()
