"""#4332: past-month catalog counts must not go down for government channels."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import yaml
from scrapers.youtube.check_channel_catalog_months import (
    _MONTHLY_SQL,
    MonthCount,
    current_month_label,
    find_drops,
    load_snapshot,
    save_snapshot,
)


def test_find_drops_flags_a_past_month_that_lost_videos(tmp_path: Path):
    previous = {
        "UC74dczS0B3MhDhUHp2ZGRPA": {
            "2026-06": 23,
            "2026-07": 22,
            "2026-08": 24,
            "2026-11": 18,
        }
    }
    # A vanished month is absent from the query result (GROUP BY only returns months that still have rows).
    current = [
        MonthCount("UC74dczS0B3MhDhUHp2ZGRPA", "2026-06", 23, "City of Tuscaloosa", "AL"),
        MonthCount("UC74dczS0B3MhDhUHp2ZGRPA", "2026-11", 18, "City of Tuscaloosa", "AL"),
    ]
    drops = find_drops(current, previous, today=date(2026, 12, 17))
    assert [(d.calendar_month, d.was, d.now) for d in drops] == [
        ("2026-07", 22, 0),
        ("2026-08", 24, 0),
    ]


def test_find_drops_ignores_the_current_month_still_filling():
    month = current_month_label(date(2026, 12, 17))
    previous = {"UC_x": {month: 10, "2026-11": 5}}
    current = [MonthCount("UC_x", month, 3), MonthCount("UC_x", "2026-11", 5)]
    assert find_drops(current, previous, today=date(2026, 12, 17)) == []


def test_snapshot_round_trip(tmp_path: Path):
    path = tmp_path / "youtube_catalog_month_counts.json"
    rows = [MonthCount("UC_a", "2026-07", 22, "A", "AL")]
    save_snapshot(path, rows, previous={})
    loaded = load_snapshot(path)
    assert loaded == {"UC_a": {"2026-07": 22}}
    save_snapshot(path, [MonthCount("UC_a", "2026-07", 20)], previous=loaded)
    # Re-read after a drop was recorded in the new snapshot (baseline moves forward).
    assert load_snapshot(path)["UC_a"]["2026-07"] == 20


def _dbt_root() -> Path:
    return Path(__file__).resolve().parents[3] / "dbt_project"


def _bronze_source_tables(dbt_root: Path) -> set[str]:
    tables: set[str] = set()
    for yml_path in (dbt_root / "models").rglob("*.yml"):
        raw = yaml.safe_load(yml_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            continue
        for src in raw.get("sources") or []:
            if isinstance(src, dict) and src.get("name") == "bronze":
                for tbl in src.get("tables") or []:
                    if isinstance(tbl, dict) and tbl.get("name"):
                        tables.add(str(tbl["name"]))
    return tables


def _served_public_views(dbt_root: Path) -> set[str]:
    sql = (dbt_root / "macros" / "publish_public_serving.sql").read_text(encoding="utf-8")
    return set(re.findall(r"'([a-z0-9_]+)'", sql))


def test_monthly_sql_only_references_relations_built_in_those_schemas():
    dbt_root = _dbt_root()
    refs = re.findall(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)", _MONTHLY_SQL, re.IGNORECASE)
    assert refs, "expected schema-qualified FROM/JOIN relations in _MONTHLY_SQL"

    project_cfg = yaml.safe_load((dbt_root / "dbt_project.yml").read_text(encoding="utf-8"))
    models_cfg = project_cfg["models"]["open_navigator_dbt"]
    bronze_tables = _bronze_source_tables(dbt_root)
    public_views = _served_public_views(dbt_root)

    for schema, table in refs:
        if schema == "gold":
            assert models_cfg["marts"]["+schema"] == "gold"
            assert (dbt_root / "models" / "marts" / f"{table}.sql").is_file(), (
                f"{schema}.{table} has no dbt mart model"
            )
        elif schema == "public":
            assert table in public_views, (
                f"{schema}.{table} is not published to public by publish_public_serving.sql"
            )
        elif schema == "bronze":
            assert table in bronze_tables, f"{schema}.{table} is not declared in a dbt bronze source"
        elif schema in ("staging", "intermediate"):
            assert (dbt_root / "models" / schema / f"{table}.sql").is_file(), (
                f"{schema}.{table} has no dbt model in {schema}/"
            )
        else:
            raise AssertionError(f"unexpected schema {schema!r} in _MONTHLY_SQL for {schema}.{table}")


def test_monthly_sql_does_not_select_state_code_from_events_channels_search():
    # #4855: gold.events_channels_search has no state_code column; state_code lives on bronze_event_youtube.
    ecs_sql = (_dbt_root() / "models" / "marts" / "events_channels_search.sql").read_text(encoding="utf-8")
    assert "as state_code" not in ecs_sql.lower()
    cte_match = re.search(
        r"government_channels\s+AS\s*\((.*?)\)",
        _MONTHLY_SQL,
        re.IGNORECASE | re.DOTALL,
    )
    assert cte_match is not None
    assert "state_code" not in cte_match.group(1).lower()
    assert "y.state_code" in _MONTHLY_SQL


def test_month_holes_dbt_test_reads_state_code_from_bronze_youtube():
    # #4858: the dbt hole test must not select ecs.state_code; that column is not on the mart.
    sql = (
        _dbt_root() / "tests" / "assert_government_channel_catalog_month_holes.sql"
    ).read_text(encoding="utf-8")
    ecs_sql = (_dbt_root() / "models" / "marts" / "events_channels_search.sql").read_text(
        encoding="utf-8"
    )
    assert "as state_code" not in ecs_sql.lower()
    assert "ecs.state_code" not in sql.lower()
    assert "y.state_code" in sql.lower()
    assert "bronze_event_youtube" in sql


def test_freshness_45d_dbt_test_reads_state_code_from_bronze_youtube():
    # #4909: the 45-day freshness test must not select state_code from the mart.
    sql = (
        _dbt_root() / "tests" / "assert_government_channel_catalog_freshness_45d.sql"
    ).read_text(encoding="utf-8")
    ecs_sql = (_dbt_root() / "models" / "marts" / "events_channels_search.sql").read_text(
        encoding="utf-8"
    )
    assert "as state_code" not in ecs_sql.lower()
    assert "ecs.state_code" not in sql.lower()
    assert "y.state_code" in sql.lower()
    assert "bronze_event_youtube" in sql
