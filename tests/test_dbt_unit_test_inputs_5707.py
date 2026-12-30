"""#5707: a dbt unit test that leaves out one of its model's inputs fails when the model is built, and dbt then skips the model.

Nothing in CI builds the warehouse, so a new ``ref`` in a model with unit tests is checked here.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

MODELS = Path(__file__).resolve().parents[1] / "dbt_project" / "models"
_COMMENT = re.compile(r"/\*.*?\*/|\{#.*?#\}|--[^\n]*", re.S)
_REF = re.compile(r"ref\(\s*['\"](\w+)['\"]\s*\)")


def test_every_unit_test_gives_all_the_inputs_of_its_model() -> None:
    sql = {p.stem: p for p in MODELS.rglob("*.sql")}
    missing = []
    for schema in MODELS.rglob("*.yml"):
        for test in (yaml.safe_load(schema.read_text(encoding="utf-8")) or {}).get("unit_tests") or []:
            reads = set(_REF.findall(_COMMENT.sub("", sql[test["model"]].read_text(encoding="utf-8"))))
            given = {r for g in test["given"] for r in _REF.findall(g["input"])}
            if reads - given - {test["model"]}:
                missing.append(f"{test['name']}: {sorted(reads - given)}")
    assert not missing, "add these inputs (rows: [] is enough): " + "; ".join(missing)
