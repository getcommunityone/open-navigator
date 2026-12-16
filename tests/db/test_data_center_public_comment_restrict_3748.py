"""#3748: praise for a rule that restricts data centers is not a side for data centers.

The served stance_bucket is the side on data centers. On a restricting item, for or against
from the extraction is kept only when the speaker's own quote says that side. The Denison
shape (conditional use permit, speaker for the item, quote that never says they want a data
center) is null, so the map card shows no side.
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/data_center_public_comment.sql"
MACROS = (
    REPO_ROOT / "dbt_project/macros/data_center_terms.sql",
    REPO_ROOT / "dbt_project/macros/data_center_side_on_centers.sql",
    REPO_ROOT / "dbt_project/macros/speaker_display_name.sql",
)

# The three counted "for" quotes on restricting items, checked against the transcripts.
DENISON_STAFF = "So again, commendation to your city staff."
DENISON_TRACK = (
    "I believe what the council is attempting to do this evening is right on track."
)
BRANDON_MEETING = "I would really like for you guys to attend one of our meetings."
CONDITIONAL_USE = (
    "Council approves data center zoning amendments requiring conditional use permits"
)
REGULATION = "Data center regulation discussion; no action taken"


def _render() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([^)]*\)\s*\}\}", "", raw)
    tables = {
        "int_data_center__public_comment": "tmp_int_dc_comment",
        "data_center_meeting_position": "tmp_dc_position",
        "int_data_center__public_comment_moment": "tmp_dc_moment",
    }
    macros = "\n".join(p.read_text(encoding="utf-8") for p in MACROS)
    return (
        jinja2.Environment()
        .from_string(macros + raw)
        .render(ref=lambda name: tables[name])
    )


def _seed(cur) -> None:
    cur.execute(
        "CREATE TEMP TABLE tmp_int_dc_comment (public_comment_id text, event_meeting_id int, event_decision_id text,"
        " decision_headline text, match_basis text, speaker_id text, speaker_role text, stance_bucket text,"
        " stance_evidence text, is_counted boolean, timestamp_start_seconds numeric)"
    )
    rows = [
        # Restricting item, speaker for the item, quote does not take a side on data centers.
        ("denison-staff", 1, "for", CONDITIONAL_USE, DENISON_STAFF),
        ("denison-track", 1, "for", CONDITIONAL_USE, DENISON_TRACK),
        ("brandon", 2, "for", REGULATION, BRANDON_MEETING),
        # "no way" never names a data center, so it is not against data centers.
        (
            "denison-noway",
            1,
            "against",
            CONDITIONAL_USE,
            "I just think we all have to stand up and just say no way.",
        ),
        # The words themselves say the side, so it is kept.
        (
            "brandon-mad",
            2,
            "against",
            REGULATION,
            "I'm really mad about that Gemini data center",
        ),
        (
            "ks-moratorium",
            3,
            "against",
            "Calling for a moratorium on data centers",
            "I am calling for a moratorium on data centers",
        ),
        (
            "need-one",
            3,
            "against",
            "A moratorium on data centers",
            "We need this data center",
        ),
        # An approval item keeps the extraction's side. The quote need not restate it.
        (
            "approve",
            4,
            "for",
            "Rezoning to allow a data center",
            "Please approve this project.",
        ),
        ("question", 1, "question", CONDITIONAL_USE, "How much water would it use?"),
    ]
    cur.executemany(
        "INSERT INTO tmp_int_dc_comment VALUES"
        " (%s, %s, null, %s, 'data_center_decision', 'speaker_resident', 'Resident', %s, %s, true, 10)",
        [
            (pid, mid, headline, stance, quote)
            for pid, mid, stance, headline, quote in rows
        ],
    )
    cur.execute(
        "CREATE TEMP TABLE tmp_dc_position (data_center_meeting_position_id text, event_meeting_id int, video_id text,"
        " meeting_date date, jurisdiction_name text, state_code text, state text)"
    )
    cur.execute(
        "INSERT INTO tmp_dc_position VALUES"
        " ('p1', 1, 'MnCde9QBigM', '2026-05-18', 'Denison', 'TX', 'Texas'),"
        " ('p2', 2, 'MCFrozzS4e0', '2026-05-01', 'Brandon', 'SD', 'South Dakota'),"
        " ('p3', 3, 'vid3', '2026-05-01', 'Testville', 'KS', 'Kansas'),"
        " ('p4', 4, 'vid4', '2026-05-01', 'Testville', 'AZ', 'Arizona')"
    )
    cur.execute(
        "CREATE TEMP TABLE tmp_dc_moment (public_comment_id text, video_id text, transcript_start_seconds numeric)"
    )


@pytest.mark.db
def test_restricting_item_for_the_rule_is_not_for_data_centers(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _seed(cur)
            cur.execute("CREATE TEMP TABLE data_center_public_comment AS " + _render())
            cur.execute(
                "SELECT public_comment_id, stance_bucket FROM data_center_public_comment"
            )
            got = {pid: stance for pid, stance in cur.fetchall()}
    finally:
        conn.close()

    assert got["denison-staff"] is None
    assert got["denison-track"] is None
    assert got["brandon"] is None
    assert got["denison-noway"] is None
    assert got["brandon-mad"] == "against"
    assert got["ks-moratorium"] == "against"
    assert got["need-one"] == "for"
    assert got["approve"] == "for"
    assert got["question"] == "question"
