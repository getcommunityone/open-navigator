"""The lite prompt asks for a discussion window on each decision (#559). No network."""

from __future__ import annotations

from pathlib import Path

from llm.gemini.part1_schema import validate_part1

LITE = (Path(__file__).resolve().parents[3] / "prompts" / "policy_analysis_lite.md").read_text(encoding="utf-8")


def test_lite_prompt_schema_names_media_anchor_bounds_on_decisions():
    schema = LITE[LITE.index("## JSON Schema"):]
    decisions_block = schema[schema.index('"decisions": ['):schema.index('"public_participation": [\n')]
    assert '"media_anchor"' in decisions_block
    assert "timestamp_start_seconds" in decisions_block
    assert "timestamp_end_seconds" in decisions_block


def test_lite_prompt_forbids_invented_times():
    assert "Never estimate or invent a time" in LITE


def test_a_decision_window_survives_validation():
    analysis = {
        "meeting": {"meeting_id": "m1", "body_name": "Council"},
        "decisions": [
            {
                "decision_id": "D001",
                "headline": "Rezoning denied",
                "media_anchor": {"timestamp_start_seconds": 120, "timestamp_end_seconds": 480},
            }
        ],
    }
    result = validate_part1(analysis)
    assert result.ok, result.errors
    anchor = result.data["decisions"][0]["media_anchor"]
    assert anchor["timestamp_start_seconds"] == 120
    assert anchor["timestamp_end_seconds"] == 480
