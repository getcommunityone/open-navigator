"""A comma left out between two `with` parts breaks a model, and no check on a pull request builds the models (#5785)."""

from __future__ import annotations

import re
from pathlib import Path

MODELS = Path(__file__).resolve().parents[1] / "dbt_project" / "models"
# ")" and then "name as (select": the comma belongs between them.
MISSING = re.compile(r"\)\s+(\w+)\s+as\s+(?:not\s+materialized\s+|materialized\s+)?\(\s*(?:select|with)\b", re.IGNORECASE)


def _missing(sql: str) -> list[str]:
    sql = re.sub(r"/\*.*?\*/|\{#.*?#\}", "", sql, flags=re.DOTALL)
    return MISSING.findall(re.sub(r"--[^\n]*", "", sql))


def test_the_check_sees_a_missing_comma():
    assert _missing("with a as (select 1)\n\nb as (\n  select 2)\nselect 1") == ["b"]
    assert _missing("with a as (select 1),\n-- the second\nb as (select 2)\nselect 1") == []


def test_every_model_has_its_commas():
    found = {str(p.relative_to(MODELS)): names for p in MODELS.rglob("*.sql") if (names := _missing(p.read_text(encoding="utf-8")))}
    assert found == {}
