"""Dagster entrypoint combining dbt assets from ``manifest.json`` and nightly jobs."""

from __future__ import annotations

from pathlib import Path

from dagster import Definitions

from navigator_dagster.dbt_assets import (
    build_dbt_assets,
    build_dbt_resource,
    build_dbt_source_specs,
)
from navigator_dagster.nightly_assets import NIGHTLY_ASSETS, NIGHTLY_JOBS, NIGHTLY_SCHEDULES
from navigator_dagster.settings import dbt_manifest_path, dbt_project_dir


def build_definitions(
    *,
    project_dir: Path | None = None,
    manifest_path: Path | None = None,
) -> Definitions:
    """Assemble the Dagster ``Definitions`` object.

    When ``manifest.json`` exists, all dbt models/seeds/snapshots are loaded
    natively via ``dagster-dbt`` for lineage and partial rebuilds. When it does
    not exist yet (for example in a fresh checkout before ``dbt parse``), the
    nightly assets and schedules still load cleanly.
    """
    resolved_project_dir = project_dir or dbt_project_dir()
    resolved_manifest = manifest_path or dbt_manifest_path(resolved_project_dir)

    assets = list(NIGHTLY_ASSETS)
    if resolved_manifest.is_file():
        assets.extend(build_dbt_source_specs(resolved_manifest))
        assets.append(build_dbt_assets(resolved_manifest))

    return Definitions(
        assets=assets,
        jobs=NIGHTLY_JOBS,
        schedules=NIGHTLY_SCHEDULES,
        resources={"dbt": build_dbt_resource(resolved_project_dir)},
    )


defs = build_definitions()
