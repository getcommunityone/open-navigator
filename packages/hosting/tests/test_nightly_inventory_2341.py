"""hosting.nightly_inventory: the nightly's models and each source's change column, from dbt's manifest (#2341)."""

from __future__ import annotations

import json

import pytest
from hosting import nightly_inventory as inv


def _manifest() -> dict:
    def model(name, deps, mat="table", **cfg):
        return {
            f"model.p.{name}": {
                "name": name,
                "resource_type": "model",
                "config": {"materialized": mat, **cfg},
                "depends_on": {"nodes": deps},
            }
        }

    nodes = {}
    nodes.update(model("stg_a", ["source.p.bronze.a"], mat="view"))
    nodes.update(model("stg_b", ["source.p.bronze.b", "seed.p.topics"], mat="view"))
    nodes.update(
        model(
            "docs",
            ["model.p.stg_a", "model.p.stg_b"],
            mat="incremental",
            unique_key=["id", "kind"],
            incremental_strategy="merge",
        )
    )
    nodes.update(model("browse", ["model.p.docs", "source.p.bronze.c"]))
    nodes.update(model("unrelated", ["source.p.bronze.z"]))
    nodes["seed.p.topics"] = {
        "name": "topics",
        "resource_type": "seed",
        "config": {},
        "depends_on": {"nodes": []},
    }
    sources = {
        "source.p.bronze.a": {
            "schema": "bronze",
            "name": "a",
            "loaded_at_field": "fetched_at",
            "columns": {},
        },
        "source.p.bronze.b": {
            "schema": "bronze",
            "name": "b",
            "identifier": "b_raw",
            "loaded_at_field": None,
            "columns": {"id": {}, "created_at": {}, "ingested_at": {}},
        },
        "source.p.bronze.c": {
            "schema": "bronze",
            "name": "c",
            "loaded_at_field": None,
            "columns": {"id": {}},
        },
        "source.p.bronze.z": {
            "schema": "bronze",
            "name": "z",
            "loaded_at_field": None,
            "columns": {},
        },
    }
    return {"nodes": nodes, "sources": sources}


def test_walks_upstream_of_the_selector_only():
    models, sources = inv.build_inventory(_manifest(), ["+browse"])
    assert {m.name for m in models} == {"browse", "docs", "stg_a", "stg_b"}
    assert [s.relation for s in sources] == ["bronze.a", "bronze.b_raw", "bronze.c"]


def test_change_column_prefers_freshness_then_declared_then_none():
    _, sources = inv.build_inventory(_manifest(), ["+browse"])
    by = {s.relation: s for s in sources}
    assert by["bronze.a"].change_column == "fetched_at"
    assert by["bronze.b_raw"].change_column == "ingested_at"  # ingested beats created
    assert by["bronze.b_raw"].candidates == ["ingested_at", "created_at"]
    assert by["bronze.c"].change_column == "none declared"


def test_incremental_strategy_and_key_and_run_results():
    results = {
        "model.p.docs": {
            "unique_id": "model.p.docs",
            "execution_time": 4000.5,
            "status": "success",
            "adapter_response": {"rows_affected": 162000},
        },
        "model.p.browse": {
            "unique_id": "model.p.browse",
            "execution_time": 12.0,
            "status": "success",
            "adapter_response": {"rows_affected": -1},
        },
    }
    models, _ = inv.build_inventory(_manifest(), ["+browse"], results)
    assert models[0].name == "docs"  # slowest measured first
    assert (models[0].strategy, models[0].unique_key, models[0].rows) == (
        "merge",
        "id, kind",
        162000,
    )
    assert (
        models[1].name == "browse"
        and models[1].rows is None
        and models[1].strategy is None
    )
    _, sources = inv.build_inventory(_manifest(), ["+browse"])
    text = inv.render_markdown(models, sources, measured=True)
    assert (
        "| `docs` | incremental | merge | `id, kind` | 4,000.5 | 162,000 | success | — |"
        in text
    )
    assert "| `bronze.c` | none declared | — | — | 1 |" in text
    assert text.startswith(
        "4 models (2 view, 1 incremental, 1 table) read 3 sources; 1 sources declare no change"
    )


def test_rejects_missing_model_and_downstream_selection():
    with pytest.raises(KeyError):
        inv.build_inventory(_manifest(), ["+nope"])
    with pytest.raises(ValueError):
        inv.build_inventory(_manifest(), ["browse+"])


def test_cli_writes_markdown(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(_manifest()))
    out = tmp_path / "inv.md"
    assert (
        inv.main(["--manifest", str(path), "--select", "+browse", "--out", str(out)])
        == 0
    )
    assert "### Sources" in out.read_text()
    assert inv.main(["--manifest", str(tmp_path / "missing.json")]) == 2
