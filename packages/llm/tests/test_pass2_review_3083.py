"""Tests for showing disagreeing-vote notes beside unclear items on the Pass 2 review page (#3083)."""

from __future__ import annotations

import json
from pathlib import Path

from llm.gemini import pass2_review


def test_review_page_shows_disagreement_note_beside_unclear_item(tmp_path: Path) -> None:
    vid = "lyDaKVSvZD8"
    folder = tmp_path / vid
    folder.mkdir(parents=True)
    report = {
        "video_id": vid,
        "passed": False,
        "problems": [
            "I8: 2 votes disagree (failed, passed)",
            "I9: 2 votes disagree (tabled, passed)",
        ],
        "outcomes": {"I8": "unclear", "I9": "passed", "I10": "no_vote"},
        "items": [
            {"item_id": "I8", "title": "Amendment then main motion", "turn_id": "T1"},
            {"item_id": "I9", "title": "Already settled item", "turn_id": "T2"},
            {"item_id": "I10", "title": "Discussion only", "turn_id": "T3"},
        ],
        "sides_kept": [],
        "summary": {"title": "Council meeting", "text": "Summary text."},
        "meeting": {"body_heard": "City Council"},
        "model_used": "claude-sonnet-5-5",
        "cost_usd": 0.1,
    }
    (folder / "pass2-v3-report.json").write_text(json.dumps(report), encoding="utf-8")

    records = pass2_review.collect(
        tmp_path,
        [{"video_id": vid, "place": "Tuscaloosa, AL", "date": "2026-12-10", "title": "Regular Meeting"}],
    )
    assert len(records) == 1
    by_title = {item["title"]: item for item in records[0]["items"]}
    assert by_title["Amendment then main motion"]["outcome"] == "unclear"
    assert by_title["Amendment then main motion"]["outcome_note"] == "2 votes disagree (failed, passed)"
    # Only unclear items carry the disagreement note.
    assert by_title["Already settled item"]["outcome_note"] is None
    assert by_title["Discussion only"]["outcome_note"] is None

    html = pass2_review.render(records, title="Review", spent_total=0.1)
    assert "2 votes disagree (failed, passed)" in html
    assert "i.outcome_note" in html
