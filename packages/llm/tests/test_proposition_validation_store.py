"""#1985: the #1792 results file lands in bronze as written, one row per (proposition, axis)."""

from __future__ import annotations

import json

import pytest
from llm.typesafe import proposition_validation_store as pv

RESULT = {
    "schema_version": 1,
    "topic": "guns",
    "generated_at": "2026-12-05T22:00:00+00:00",
    "model": "jev-1.14.0",
    "estimated_usd": 0.02,
    "input_tokens": 1000,
    "propositions": {
        "guns.p1-restrict": {
            "question_version": "abc123def456",
            "question_version_current": True,
            "axes": {
                "public_presence": {
                    "n": 50,
                    "directional": 25,
                    "negatives": 25,
                    "correct": 47,
                    "accuracy": 0.94,
                    "false_directional": 0,
                    "counts_ok": True,
                    "written_passed": True,
                    "consistency": {
                        "rerun": 1.0,
                        "shuffle": 0.98,
                        "paraphrase": 0.96,
                        "wrong_topic": 1.0,
                    },
                    "consistency_passed": True,
                    "validation_passed": True,
                    "failures": [],
                },
                "officials": {
                    "n": 10,
                    "directional": 5,
                    "negatives": 5,
                    "correct": 6,
                    "accuracy": 0.6,
                    "false_directional": 3,
                    "counts_ok": False,
                    "written_passed": False,
                    "consistency": {},
                    "consistency_passed": False,
                    "validation_passed": False,
                    "failures": ["accuracy 0.60 < 0.90"],
                },
            },
        }
    },
}


def test_one_row_per_proposition_and_axis_values_as_written() -> None:
    rows = pv.rows_from_result(RESULT, "guns.json")
    by_axis = {r["axis"]: r for r in rows}
    assert set(by_axis) == {"public_presence", "officials"}
    assert by_axis["public_presence"]["validation_passed"] is True
    assert by_axis["officials"]["validation_passed"] is False
    assert by_axis["officials"]["accuracy"] == 0.6
    assert json.loads(by_axis["officials"]["failures"]) == ["accuracy 0.60 < 0.90"]
    assert all(
        r["question_version"] == "abc123def456" and r["topic_slug"] == "guns"
        for r in rows
    )


def test_every_column_is_filled() -> None:
    row = pv.rows_from_result(RESULT, "guns.json")[0]
    assert set(row) == set(pv.COLUMNS)


def test_unknown_schema_is_refused() -> None:
    with pytest.raises(pv.UnknownSchema):
        pv.rows_from_result({**RESULT, "schema_version": 2}, "guns.json")


def test_reload_is_a_no_op() -> None:
    sql = " ".join(pv.UPSERT_SQL.split())
    assert (
        "ON CONFLICT (proposition_slug, axis, question_version, generated_at) DO NOTHING"
        in sql
    )


def test_dry_run_reads_a_folder(tmp_path) -> None:
    (tmp_path / "guns.json").write_text(json.dumps(RESULT), encoding="utf-8")
    assert pv.main(["--dir", str(tmp_path), "--dry-run"]) == 0
