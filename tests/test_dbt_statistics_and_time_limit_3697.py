"""Static checks that every dbt model gets a query time limit and planner statistics (#3697).

A 46-row table with no statistics made one build run for more than 9 hours, and nothing stopped it.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

DBT = Path(__file__).resolve().parents[1] / "dbt_project"
PROJECT = yaml.safe_load((DBT / "dbt_project.yml").read_text())
MACROS = DBT / "macros"
# "not exists (... where x.col in (a.b, coalesce(...)))": the planner can't hash this and guesses how many rows survive.
NOT_EXISTS_IN_COLUMNS = re.compile(
    r"not\s+exists\s*\(\s*select\s+1\s+from\s+\S+(?:\s*\}\}|[^()]|\([^()]*\))*?where\s+\w+\.\w+\s+in\s*\(\s*\w+\.\w+\s*,",
    re.IGNORECASE,
)


def test_every_model_has_the_time_limit() -> None:
    assert "build_time_limit()" in PROJECT["models"]["open_navigator_dbt"]["+pre-hook"]
    assert "set local statement_timeout" in (MACROS / "build_time_limit.sql").read_text()


def test_models_and_seeds_collect_statistics_after_commit() -> None:
    for kind in ("models", "seeds"):
        hooks = PROJECT[kind]["open_navigator_dbt"]["+post-hook"]
        hook = next(h for h in hooks if "ensure_table_statistics()" in h["sql"])
        assert hook["transaction"] is False, f"{kind}: ANALYZE must not run while the swap lock is held"


def test_no_model_excludes_rows_with_not_exists_in_two_columns() -> None:
    offenders = [
        str(p.relative_to(DBT)) for p in (DBT / "models").rglob("*.sql") if NOT_EXISTS_IN_COLUMNS.search(p.read_text())
    ]
    assert not offenders, "write two plain NOT EXISTS instead of IN (a, b): " + ", ".join(offenders)


def test_the_pattern_catches_the_old_form() -> None:
    old = """where not exists (
        select 1 from {{ ref('student_event_video') }} as sv
        where sv.video_id in (m.video_id, coalesce(k.meeting_key, m.video_id))
    )"""
    new = "where not exists (select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m.video_id)"
    assert NOT_EXISTS_IN_COLUMNS.search(old)
    assert not NOT_EXISTS_IN_COLUMNS.search(new)
