"""#2725: stg_openpublica__transcript carries the timed segments, without speaker names, so a quote starts at its second."""
from __future__ import annotations

import json
import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/staging/stg_openpublica__transcript.sql"

RAW = {
    "text": "Good evening. Next item is the business license fee.",
    "segments": [
        {"id": 0, "start": 3.5, "end": 5.0, "text": "Good evening.", "speaker": "Jane Resident", "no_speech_prob": 0.0},
        {"id": 1, "start": 61.004, "end": 66.0, "text": "Next item is the business license fee.", "no_speech_prob": 0.1},
        {"id": 2, "start": None, "end": 70.0, "text": "no start time"},
    ],
}


def _render() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([^)]*\)\s*\}\}", "", raw)
    return jinja2.Environment().from_string(raw).render(source=lambda *_: "tmp_openpublica_transcript")


@pytest.mark.db
def test_segments_are_start_and_text_only(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TEMP TABLE tmp_openpublica_transcript (meeting_id text, transcript_text text, char_count int,"
                " segment_count int, status text, fetched_at timestamptz, raw jsonb)"
            )
            cur.execute(
                "INSERT INTO tmp_openpublica_transcript VALUES ('m1', %s, 50, 2, 'ok', now(), %s), ('m2', 'text', 4, 0, 'ok', now(), '{}')",
                (RAW["text"], json.dumps(RAW)),
            )
            cur.execute(_render())
            cols = [d.name for d in cur.description]
            rows = {r[cols.index("meeting_id")]: r[cols.index("segments")] for r in cur.fetchall()}
        assert rows["m1"] == [{"start": 3.5, "text": "Good evening."}, {"start": 61.0, "text": "Next item is the business license fee."}]
        assert "Jane" not in json.dumps(rows["m1"])  # no speaker name or label is carried
        assert rows["m2"] is None  # no segments in the response: nothing invented
    finally:
        conn.close()
