"""Known answers for the Part 1 amount-format check and the prompt rule it checks (#2166)."""

import json
from pathlib import Path

import pytest
from llm.gemini.part1_amount_check import amount_problem, check_files, main

PROMPT = Path(__file__).resolve().parents[6] / "prompts" / "policy_analysis_part_1.md"


@pytest.mark.parametrize("value", [None, 258559.25, 1200000, 45, 0, -1500.5])
def test_plain_amounts(value):
    assert amount_problem(value) is None


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        ("258559.25", "string"),
        ("258,559,25", "decimal comma"),
        ("732,19", "decimal comma"),
        ("258.559,25", "decimal comma"),
        ("258,559.25", "thousands separator"),
        ("1.279.840", "thousands separator"),
        ("$1,200", "currency sign"),
        ("1.2 to 1.3 million", "free text"),
        ("TBD", "free text"),
        (True, "boolean"),
        (float("nan"), "not finite"),
    ],
)
def test_amounts_that_are_not_plain(value, problem):
    assert amount_problem(value) == problem


def test_check_files_counts_saved_outputs(tmp_path):
    (tmp_path / "a_policy_analysis_part_1.json").write_text(
        json.dumps({"meeting": {}, "financial_items": [{"financial_item_id": "FIN001", "amount": 258559.25}, {"financial_item_id": "FIN002", "amount": None}]})
    )
    (tmp_path / "b.json").write_text(json.dumps({"analysis": {"financial_items": [{"financial_item_id": "FIN001", "amount": "258,559,25"}]}}))
    (tmp_path / "b.meta.json").write_text(json.dumps({"financial_items": [{"amount": "x"}]}))  # meta files are skipped
    (tmp_path / "broken.json").write_text("{not json")
    report = check_files([tmp_path])
    assert (report.files, report.amounts, report.plain, report.unreadable) == (2, 3, 2, 1)
    assert report.problems == {"decimal comma": 1}
    assert main([str(tmp_path)]) == 1
    (tmp_path / "b.json").unlink()
    assert main([str(tmp_path)]) == 0


def test_prompt_asks_for_plain_dollar_amounts():
    text = PROMPT.read_text(encoding="utf-8")
    assert "Governance extraction prompt v3" in text
    assert "## Dollar amounts (`financial_items[].amount`)" in text
    assert "no thousands separators" in text and "258559.25" in text
    # The schema example no longer shows a bare 0 that says nothing about the format.
    assert '"amount": 0,' not in text
