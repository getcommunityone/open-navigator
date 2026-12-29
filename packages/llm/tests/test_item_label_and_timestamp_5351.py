"""Guard run-together agenda labels, timestamp seconds, and item-specific headlines (#5351). No network."""

from __future__ import annotations

from pathlib import Path

from llm.gemini.legislation_analysis import extract_agenda_labels_from_text
from llm.gemini.part1_schema import validate_part1

LITE = (Path(__file__).resolve().parents[3] / "prompts" / "policy_analysis_lite.md").read_text(encoding="utf-8")


def test_run_together_item_number_and_ordinance_split_cleanly():
    labels = extract_agenda_labels_from_text("item number 226-0-1688")
    assert "2" in labels
    assert "26-O-1688" in labels
    assert "226" not in labels

    spaced = extract_agenda_labels_from_text("item number 2 26-O-1688")
    assert "2" in spaced
    assert "26-O-1688" in spaced

    res_labels = extract_agenda_labels_from_text("resolution 26-R-4467")
    assert "26-R-4467" in res_labels


def test_media_anchor_parses_clock_strings_and_rejects_negative_values():
    clock = {
        "meeting": {"meeting_id": "m1", "body_name": "Finance/Executive Committee"},
        "decisions": [
            {
                "decision_id": "D001",
                "headline": "Hold bid blackout ordinance",
                "outcome": "Held",
                "media_anchor": {
                    "timestamp_start_seconds": "30:20",
                    "timestamp_end_seconds": "01:02:03",
                    "duration_seconds": 1903,
                },
            }
        ],
    }
    res = validate_part1(clock)
    assert res.ok, res.errors
    anchor = res.data["decisions"][0]["media_anchor"]
    assert anchor["timestamp_start_seconds"] == 1820
    assert anchor["timestamp_end_seconds"] == 3723
    assert anchor["duration_seconds"] == 1903

    neg = {
        "meeting": {"meeting_id": "m1", "body_name": "Finance/Executive Committee"},
        "decisions": [
            {
                "decision_id": "D001",
                "headline": "Hold bid blackout ordinance",
                "media_anchor": {"timestamp_start_seconds": -5},
            }
        ],
    }
    neg_res = validate_part1(neg)
    assert not neg_res.ok


def test_lite_prompt_has_total_seconds_and_item_headline_rules():
    assert "1820" in LITE and "3020" in LITE
    low = LITE.lower()
    assert "total seconds" in low
    assert "own item" in low or "that specific item" in low


def test_held_and_approved_items_on_same_subject_keep_distinct_headlines():
    analysis = {
        "meeting": {"meeting_id": "T9-0iQL58xE", "body_name": "Finance/Executive Committee"},
        "decisions": [
            {
                "decision_id": "D001",
                "headline": "Hold bid blackout and protest ordinance (26-O-1688)",
                "decision_statement": "Committee held ordinance 26-O-1688 on competitive-bid blackout periods and protests.",
                "outcome": "Held",
                "vote_tally": {"yes": 6, "no": 0},
                "media_anchor": {"timestamp_start_seconds": 1828, "timestamp_end_seconds": 1890},
            },
            {
                "decision_id": "D002",
                "headline": "Approve procurement code rewrite task force (26-R-4467)",
                "decision_statement": "Committee approved substitute resolution 26-R-4467 creating a procurement code rewrite task force.",
                "outcome": "Approved",
                "vote_tally": {"yes": 6, "no": 0},
                "media_anchor": {"timestamp_start_seconds": 2079, "timestamp_end_seconds": 2240},
            },
        ],
    }
    res = validate_part1(analysis)
    assert res.ok, res.errors
    d1, d2 = res.data["decisions"]
    assert d1["outcome"] == "Held" and "blackout" in d1["headline"].lower()
    assert d2["outcome"] == "Approved" and "task force" in d2["headline"].lower()
