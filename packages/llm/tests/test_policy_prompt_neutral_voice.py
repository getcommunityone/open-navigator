"""Release review v1.0.0-rc.1: the policy prompts ask for no goal or judgement in our own voice (AGENTS.md #4493).

"Why it matters" and "The big picture" were written as "ensuring data centers are integrated thoughtfully" and "local
governments are grappling with ...". The serve-time filter (api/neutral_voice.py) catches today's rows; these rules
keep new reads from writing them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
RULE = "Never state a goal or judgement in our own voice"


@pytest.mark.parametrize("name", ["policy_analysis_part_1.md", "policy_analysis_part_2.md"])
def test_prompt_forbids_our_own_voice(name: str) -> None:
    text = (ROOT / "prompts" / name).read_text(encoding="utf-8")
    assert RULE in text
    assert "attribute it" in text


def test_part1_drops_resident_stakes_framing() -> None:
    text = (ROOT / "prompts" / "policy_analysis_part_1.md").read_text(encoding="utf-8")
    assert "`why_it_matters` = resident stakes" not in text
    assert "who the item affects and how, as the record shows it" in text
