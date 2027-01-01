"""#6022: a mart that tests a relationship to another mart table also declares the key, or says why it can't.

A ``relationships`` test says "this column is that table's key", but it puts nothing in Postgres and draws no line in
the ER diagrams. 76 of them had no key behind them. Declare the key in ``schema.yml`` (``type: foreign_key``, or
``config.meta.deferred_foreign_key`` for a large or nightly table), or add the pair here with its reason. The reasons
are explained in ``web_docs/docs/development/dbt-foreign-keys-cascade-drop.md``.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

MARTS = Path(__file__).resolve().parents[1] / "dbt_project" / "models" / "marts"
REF = re.compile(r"""ref\(\s*['"]([^'"]+)['"]""")

#: Partitioned by extracted_at: Postgres allows no unique key on their id alone, so nothing can reference it.
PARTITIONED = {"event_decision", "event_place", "event_person"}
#: Built as a view: a view has no keys.
VIEWS = {"event_youtube_with_jurisdiction", "event_place_geocoded"}
SELF = "a key from a table to itself breaks dbt's table swap"
#: Their key is added when the table is first made (macros/event_extractions.sql), which dbt's contract can't do for a
#: partitioned incremental table.
EVENT_MACRO = "macros/event_extractions.sql adds the key"
NO_KEY = {
    **{
        (name, "analysis_id"): EVENT_MACRO
        for name in ("event_bill", "event_decision", "event_financial_item", "event_person", "event_place", "event_topic")
    },
    ("event_organization", "first_seen_analysis_id"): EVENT_MACRO,
    ("event_organization", "last_seen_analysis_id"): EVENT_MACRO,
    ("events_text_search", "event_id"): "event ids are renumbered nightly, so stale ids remain (#786)",
    ("jurisdictions", "governing_jurisdiction_id"): SELF,
    ("meeting_source_map", "meeting_key"): SELF,
    ("tag", "parent_tag_id"): SELF,
    ("topic_question_reason", "replaced_by_id"): SELF + "; the model's post_hook adds it",
    ("place_meeting_mention", "place_id"): "points at a different table for each kind of place",
}


def _models() -> dict[str, dict]:
    out = {}
    for path in sorted(MARTS.rglob("*.yml")):
        for model in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("models") or []:
            out[model["name"]] = model
    return out


def _declared(model: dict) -> set[tuple[str, str]]:
    """(column, parent) for every foreign key the model declares, built by dbt or added after."""
    keys = set()
    for c in model.get("constraints") or []:
        if c.get("type") == "foreign_key" and (m := REF.search(c.get("to") or "")):
            keys |= {(col, m.group(1)) for col in c.get("columns") or []}
    for col in model.get("columns") or []:
        for c in col.get("constraints") or []:
            if c.get("type") == "foreign_key" and (m := REF.search(c.get("to") or "")):
                keys.add((col["name"], m.group(1)))
        if later := ((col.get("config") or {}).get("meta") or {}).get("deferred_foreign_key"):
            keys.add((col["name"], later["to"]))
    return keys


def _tested(model: dict) -> set[tuple[str, str]]:
    pairs = set()
    for col in model.get("columns") or []:
        for test in (col.get("tests") or []) + (col.get("data_tests") or []):
            args = test.get("relationships") if isinstance(test, dict) else None
            if args and (m := REF.search((args.get("arguments") or args).get("to") or "")):
                pairs.add((col["name"], m.group(1)))
    return pairs


def _gaps(models: dict[str, dict]) -> list[str]:
    gaps = []
    for name, model in models.items():
        if name in VIEWS:
            continue
        keyed = {col for col, _ in _declared(model)}
        for col, parent in sorted(_tested(model)):
            if col in keyed or parent not in models or parent in PARTITIONED | VIEWS or (name, col) in NO_KEY:
                continue
            gaps.append(f"{name}.{col} -> {parent}")
    return gaps


def test_every_tested_relationship_between_marts_has_a_key_or_a_reason():
    assert _gaps(_models()) == []


def test_a_tested_relationship_with_no_key_is_caught():
    child = {"name": "c", "columns": [{"name": "p_id", "tests": [{"relationships": {"to": "ref('p')", "field": "p_id"}}]}]}
    assert _gaps({"c": child, "p": {"name": "p"}}) == ["c.p_id -> p"]


def test_deferred_keys_name_a_real_mart_and_column():
    models = _models()
    for name, model in models.items():
        for col in model.get("columns") or []:
            later = ((col.get("config") or {}).get("meta") or {}).get("deferred_foreign_key")
            if later:
                assert set(later) == {"to", "to_column"}, name
                parent = {c["name"] for c in models[later["to"]].get("columns") or []}
                assert later["to_column"] in parent, f"{name}.{col['name']}"


def test_every_exception_still_exists():
    models = _models()
    for name, col in NO_KEY:
        assert col in {c["name"] for c in models[name].get("columns") or []}, f"{name}.{col}"
