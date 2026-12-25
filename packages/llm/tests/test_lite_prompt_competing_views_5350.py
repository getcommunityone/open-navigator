"""The lite prompt asks for competing views on each decision (#5350). No network."""

from __future__ import annotations

from pathlib import Path

from llm.gemini.part1_schema import validate_part1

LITE = (Path(__file__).resolve().parents[3] / "prompts" / "policy_analysis_lite.md").read_text(encoding="utf-8")


def test_lite_prompt_has_competing_views_section_with_unanimous_rule():
    assert "## Competing views" in LITE
    section = LITE[LITE.index("## Competing views"):LITE.index("## Rules")]
    for key in (
        "competing_views",
        "dominant_view",
        "counter_views",
        "view_label",
        "problem_diagnosis",
        "causal_story",
        "proposed_remedy",
        "held_by",
    ):
        assert key in section, f"missing {key} in Competing views instructions"
    assert "unanimous" in section.lower()


def test_lite_prompt_schema_includes_competing_views_on_decisions():
    schema = LITE[LITE.index("## JSON Schema"):]
    decisions_block = schema[schema.index('"decisions": ['):schema.index('"public_participation": [\n')]
    assert '"competing_views"' in decisions_block
    assert '"dominant_view"' in decisions_block
    assert '"counter_views"' in decisions_block
    for key in ("view_label", "problem_diagnosis", "causal_story", "proposed_remedy", "held_by"):
        assert f'"{key}"' in decisions_block, f"missing {key} in decisions schema"


def test_decision_with_both_views_survives_validation():
    analysis = {
        "meeting": {"meeting_id": "m1", "body_name": "Council"},
        "decisions": [
            {
                "decision_id": "D001",
                "headline": "Approve Oak Street rezoning",
                "outcome": "Approved",
                "vote_tally": {"yes": 5, "no": 0},
                "competing_views": {
                    "dominant_view": {
                        "view_label": "Housing supply",
                        "problem_diagnosis": "The city lacks duplex housing.",
                        "causal_story": "Allowing duplexes adds units near transit.",
                        "proposed_remedy": "Rezone the parcel from R1 to R2.",
                        "held_by": ["jane_smith_council_member"],
                    },
                    "counter_views": [
                        {
                            "view_label": "Neighborhood parking",
                            "problem_diagnosis": "Street parking is already tight on Oak Street.",
                            "causal_story": "Additional units without off-street spaces add overflow.",
                            "proposed_remedy": "Require two off-street spaces or keep R1.",
                            "held_by": ["david_craig_resident"],
                        }
                    ],
                },
            }
        ],
    }
    result = validate_part1(analysis)
    assert result.ok, result.errors
    views = result.data["decisions"][0]["competing_views"]
    assert views["dominant_view"]["view_label"] == "Housing supply"
    assert len(views["counter_views"]) == 1
    assert views["counter_views"][0]["view_label"] == "Neighborhood parking"
    assert views["counter_views"][0]["held_by"] == ["david_craig_resident"]
