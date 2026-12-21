"""Unit tests for navigator_dagster definitions, translator, and nightly schedules."""

from __future__ import annotations

import json
from pathlib import Path

from dagster import AssetKey, DefaultScheduleStatus

from navigator_dagster.dbt_assets import OpenNavigatorDbtTranslator
from navigator_dagster.definitions import build_definitions
from navigator_dagster.nightly_assets import NIGHTLY_JOBS, NIGHTLY_SCHEDULES


def _write_minimal_manifest(path: Path) -> Path:
    """Create a minimal valid dbt manifest.json with a seed and two linked models."""
    manifest = {
        "metadata": {
            "dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
            "dbt_version": "1.9.0",
            "project_name": "open_navigator",
            "project_id": "open_navigator",
            "adapter_type": "postgres",
        },
        "nodes": {
            "seed.open_navigator.openpublica_government_override": {
                "unique_id": "seed.open_navigator.openpublica_government_override",
                "name": "openpublica_government_override",
                "resource_type": "seed",
                "package_name": "open_navigator",
                "schema": "public",
                "alias": "openpublica_government_override",
                "database": "open_navigator",
                "fqn": ["open_navigator", "openpublica_government_override"],
                "original_file_path": "seeds/openpublica_government_override.csv",
                "path": "openpublica_government_override.csv",
                "config": {"enabled": True, "materialized": "seed", "tags": []},
                "tags": [],
                "depends_on": {"nodes": [], "macros": []},
                "description": "",
                "columns": {},
                "meta": {},
            },
            "model.open_navigator.stg_openpublica__meetings": {
                "unique_id": "model.open_navigator.stg_openpublica__meetings",
                "name": "stg_openpublica__meetings",
                "resource_type": "model",
                "package_name": "open_navigator",
                "schema": "staging",
                "alias": "stg_openpublica__meetings",
                "database": "open_navigator",
                "fqn": ["open_navigator", "staging", "openpublica", "stg_openpublica__meetings"],
                "original_file_path": "models/staging/openpublica/stg_openpublica__meetings.sql",
                "path": "staging/openpublica/stg_openpublica__meetings.sql",
                "config": {"enabled": True, "materialized": "view", "tags": []},
                "tags": [],
                "depends_on": {"nodes": [], "macros": []},
                "description": "",
                "columns": {},
                "meta": {},
            },
            "model.open_navigator.meeting_openpublica": {
                "unique_id": "model.open_navigator.meeting_openpublica",
                "name": "meeting_openpublica",
                "resource_type": "model",
                "package_name": "open_navigator",
                "schema": "gold",
                "alias": "meeting_openpublica",
                "database": "open_navigator",
                "fqn": ["open_navigator", "marts", "meetings", "meeting_openpublica"],
                "original_file_path": "models/marts/meetings/meeting_openpublica.sql",
                "path": "marts/meetings/meeting_openpublica.sql",
                "config": {"enabled": True, "materialized": "table", "tags": []},
                "tags": [],
                "depends_on": {
                    "nodes": [
                        "model.open_navigator.stg_openpublica__meetings",
                        "seed.open_navigator.openpublica_government_override",
                    ],
                    "macros": [],
                },
                "description": "",
                "columns": {},
                "meta": {},
            },
        },
        "sources": {},
        "macros": {},
        "docs": {},
        "exposures": {},
        "metrics": {},
        "groups": {},
        "selectors": {},
        "disabled": {},
        "parent_map": {
            "seed.open_navigator.openpublica_government_override": [],
            "model.open_navigator.stg_openpublica__meetings": [],
            "model.open_navigator.meeting_openpublica": [
                "model.open_navigator.stg_openpublica__meetings",
                "seed.open_navigator.openpublica_government_override",
            ],
        },
        "child_map": {
            "seed.open_navigator.openpublica_government_override": [
                "model.open_navigator.meeting_openpublica"
            ],
            "model.open_navigator.stg_openpublica__meetings": [
                "model.open_navigator.meeting_openpublica"
            ],
            "model.open_navigator.meeting_openpublica": [],
        },
        "group_map": {},
        "saved_queries": {},
        "semantic_models": {},
        "unit_tests": {},
    }
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_translator_group_names() -> None:
    translator = OpenNavigatorDbtTranslator()
    assert translator.get_group_name({"resource_type": "seed", "fqn": ["p", "s"]}) == "dbt_seeds"
    assert (
        translator.get_group_name({"resource_type": "snapshot", "fqn": ["p", "sn"]})
        == "dbt_snapshots"
    )
    assert (
        translator.get_group_name(
            {"resource_type": "model", "fqn": ["open_navigator", "marts", "meetings", "foo"]}
        )
        == "dbt_marts_meetings"
    )
    assert (
        translator.get_group_name(
            {"resource_type": "model", "fqn": ["open_navigator", "staging", "bar"]}
        )
        == "dbt_staging"
    )

    source_key = translator.get_asset_key(
        {
            "resource_type": "source",
            "source_name": "bronze",
            "name": "bronze_event_youtube",
            "schema": "bronze",
        }
    )
    model_key = translator.get_asset_key(
        {
            "resource_type": "model",
            "name": "bronze_event_youtube",
            "alias": "bronze_event_youtube",
            "schema": "bronze",
            "config": {"schema": "bronze"},
        }
    )
    assert source_key != model_key
    assert source_key.path[0] == "source"


def test_nightly_schedules_default_stopped() -> None:
    by_name = {s.name: s for s in NIGHTLY_SCHEDULES}
    assert set(by_name) == {
        "gemini_free_daily_schedule",
        "openpublica_nightly_schedule",
        "topic_nightly_schedule",
        "coverage_report_schedule",
    }
    for schedule in NIGHTLY_SCHEDULES:
        assert schedule.default_status == DefaultScheduleStatus.STOPPED

    assert by_name["gemini_free_daily_schedule"].cron_schedule == "30 0 * * *"
    assert by_name["gemini_free_daily_schedule"].execution_timezone == "America/Los_Angeles"
    assert by_name["openpublica_nightly_schedule"].cron_schedule == "0 3 * * *"
    assert by_name["openpublica_nightly_schedule"].execution_timezone == "America/Chicago"
    assert by_name["topic_nightly_schedule"].cron_schedule == "30 5 * * *"
    assert by_name["coverage_report_schedule"].cron_schedule == "30 7 * * *"


def test_build_definitions_without_manifest(tmp_path: Path) -> None:
    (tmp_path / "dbt_project.yml").write_text("name: open_navigator\n", encoding="utf-8")
    missing = tmp_path / "target" / "manifest.json"
    defs = build_definitions(project_dir=tmp_path, manifest_path=missing)
    graph = defs.resolve_asset_graph()

    assert len(NIGHTLY_JOBS) == 4
    for expected in (
        AssetKey("gemini_free_daily"),
        AssetKey("openpublica_nightly_pull"),
        AssetKey("openpublica_nightly_dbt"),
        AssetKey("topic_nightly"),
        AssetKey("coverage_report"),
    ):
        assert expected in graph.get_all_asset_keys()


def test_build_definitions_with_manifest(tmp_path: Path) -> None:
    (tmp_path / "dbt_project.yml").write_text("name: open_navigator\n", encoding="utf-8")
    manifest_path = _write_minimal_manifest(tmp_path / "manifest.json")
    defs = build_definitions(project_dir=tmp_path, manifest_path=manifest_path)
    graph = defs.resolve_asset_graph()
    keys = graph.get_all_asset_keys()

    # Asset keys follow dbt defaults (schema/name or model name depending on translator).
    assert any(key.path[-1] == "openpublica_government_override" for key in keys)
    assert any(key.path[-1] == "stg_openpublica__meetings" for key in keys)
    assert any(key.path[-1] == "meeting_openpublica" for key in keys)

    mart_key = next(key for key in keys if key.path[-1] == "meeting_openpublica")
    parent_names = {parent.path[-1] for parent in graph.get(mart_key).parent_keys}
    assert {"stg_openpublica__meetings", "openpublica_government_override"} <= parent_names
