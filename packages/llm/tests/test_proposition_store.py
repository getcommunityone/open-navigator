"""#1794: the bronze table and row builder for v4 proposition readings. No database, no Jev."""

import re
from pathlib import Path

import pytest
import yaml
from llm.typesafe import proposition_store as ps

DBT = Path(__file__).resolve().parents[3] / "dbt_project"


def _create_columns() -> list[str]:
    return re.findall(
        r"^\s{4}(\w+)\s+(?:text|integer|jsonb|boolean|timestamptz)\b",
        ps.CREATE_SQL,
        re.MULTILINE,
    )


def _rows(**kw):
    base: dict = dict(  # noqa: C408
        video_id="v1",
        episode_no=2,
        proposition_slug="parking.p4-enforcement",
        question_version="abc123abc123",
        topic_id=100116,
        coverage_ok=True,
        model="jev-test",
    )
    base.update(kw)
    return ps.reading_rows(**base)


def test_create_and_upsert_columns_match_and_the_key_is_the_grain() -> None:
    assert _create_columns() == list(ps.COLUMNS)
    assert "PRIMARY KEY (video_id, episode_no, proposition_slug, question_version, axis)" in ps.CREATE_SQL
    assert "ON CONFLICT (video_id, episode_no, proposition_slug, question_version, axis) DO UPDATE" in ps.UPSERT_SQL
    assert "probabilities = EXCLUDED.probabilities" in ps.UPSERT_SQL
    assert "video_id = EXCLUDED.video_id" not in ps.UPSERT_SQL
    assert "DROP" not in ps.CREATE_SQL.upper() and "DELETE" not in ps.UPSERT_SQL.upper()


def test_rows_carry_axis_regime_and_json_probabilities() -> None:
    rows = _rows(
        answers={
            "public_presence": ("both_heard", {"both_heard": 0.8, "for_only": 0.2}),
            "officials": ("consent_vote", None),
            "outcome": ("adopted", {"adopted": 0.9}),
        },
    )
    by_axis = {r["axis"]: r for r in rows}
    assert by_axis["public_presence"]["regime"] == "sides_heard"
    assert by_axis["public_presence"]["probabilities"] == '{"both_heard": 0.8, "for_only": 0.2}'
    assert by_axis["officials"]["regime"] is None and by_axis["officials"]["probabilities"] is None
    assert all(set(r) == set(ps.COLUMNS) for r in rows)


def test_separable_turns_read_as_turn_balance() -> None:
    rows = _rows(
        answers={
            "public_presence": ("for_only", None),
            "public_balance": ("mostly_for", None),
        },
        turns_separable=True,
    )
    assert {r["axis"]: r["regime"] for r in rows} == {
        "public_presence": "turn_balance",
        "public_balance": "turn_balance",
    }


def test_unknown_axis_raises() -> None:
    with pytest.raises(ValueError):
        _rows(answers={"public_stance": ("for_only", None)})


def test_upsert_writes_each_row_and_commits() -> None:
    class Cur:
        def __init__(self):
            self.calls = []

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            self.calls.append((sql, params))

    class Conn:
        def __init__(self):
            self.cur, self.commits = Cur(), 0

        def cursor(self):
            return self.cur

        def commit(self):
            self.commits += 1

    conn = Conn()
    rows = _rows(answers={"outcome": ("adopted", None), "officials": ("for_only", None)})
    assert ps.upsert_readings(conn, rows) == 2 and conn.commits == 1
    assert [c[0] for c in conn.cur.calls] == [ps.UPSERT_SQL] * 2
    assert ps.upsert_readings(conn, []) == 0


def test_dbt_source_lists_exactly_the_writer_columns() -> None:
    staging = yaml.safe_load((DBT / "models" / "staging" / "_staging.yml").read_text())
    source = next(
        t
        for src in staging["sources"]
        for t in src.get("tables", [])
        if t["name"] == "bronze_transcript_proposition_jev"
    )
    assert [c["name"] for c in source["columns"]] == list(ps.COLUMNS)
