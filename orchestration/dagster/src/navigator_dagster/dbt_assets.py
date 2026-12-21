"""dbt assets loaded natively from ``dbt_project/target/manifest.json``."""

from collections.abc import Mapping
import json
import os
from pathlib import Path
from typing import Any

from dagster import AssetExecutionContext, AssetKey, AssetSpec, AssetsDefinition
from dagster_dbt import DagsterDbtTranslator, DbtCliResource, dbt_assets


class OpenNavigatorDbtTranslator(DagsterDbtTranslator):
    """Map dbt nodes to clean asset keys and groups reflecting warehouse layers."""

    def get_asset_key(self, dbt_resource_props: Mapping[str, Any]) -> AssetKey:
        base_key = super().get_asset_key(dbt_resource_props)
        # Several bronze tables in open-navigator are declared as both a dbt source
        # and a dbt model in the same schema. Prefix sources so keys stay unique.
        if dbt_resource_props.get("resource_type") == "source":
            return AssetKey(["source", *base_key.path])
        return base_key

    def get_group_name(self, dbt_resource_props: Mapping[str, Any]) -> str | None:
        resource_type = dbt_resource_props.get("resource_type")
        if resource_type == "seed":
            return "dbt_seeds"
        if resource_type == "snapshot":
            return "dbt_snapshots"
        if resource_type == "source":
            return "dbt_sources"

        fqn = dbt_resource_props.get("fqn") or []
        # Typical fqn: ["open_navigator", "marts", "meetings", "meeting_openpublica"]
        if len(fqn) >= 3:
            layer = str(fqn[1])
            sublayer = str(fqn[2]) if len(fqn) >= 4 else ""
            if sublayer:
                return f"dbt_{layer}_{sublayer}"
            return f"dbt_{layer}"
        if len(fqn) == 2:
            return f"dbt_{fqn[1]}"
        return "dbt_models"


def build_dbt_source_specs(manifest_path: Path) -> list[AssetSpec]:
    """Build external ``AssetSpec`` stubs for dbt sources declared in the manifest.

    Registering sources as explicit external assets prevents Dagster's
    ``resolve_assets_def_deps`` from matching a source dependency back onto a
    dbt model that shares the same ``table_name`` metadata (e.g. ``bronze_*``).
    """
    translator = OpenNavigatorDbtTranslator()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sources = manifest.get("sources") or {}
    specs: dict[AssetKey, AssetSpec] = {}
    for props in sources.values():
        key = translator.get_asset_key(props)
        specs[key] = AssetSpec(
            key=key,
            group_name=translator.get_group_name(props),
            description=props.get("description") or None,
        )
    return list(specs.values())


def build_dbt_resource(project_dir: Path) -> DbtCliResource:
    """Create a ``DbtCliResource`` configured for the local ``dbt_project``.

    Only passes ``profiles_dir`` when ``<project_dir>/profiles.yml`` exists so
    importing definitions in CI or a fresh checkout (where ``profiles.yml`` is
    gitignored) still succeeds.
    """
    profiles_dir = project_dir if (project_dir / "profiles.yml").is_file() else None
    return DbtCliResource(
        project_dir=os.fspath(project_dir),
        profiles_dir=os.fspath(profiles_dir) if profiles_dir else None,
    )


def build_dbt_assets(manifest_path: Path) -> AssetsDefinition:
    """Build the ``@dbt_assets`` definition from a compiled ``manifest.json``."""

    @dbt_assets(
        manifest=manifest_path,
        dagster_dbt_translator=OpenNavigatorDbtTranslator(),
        name="open_navigator_dbt_assets",
    )
    def open_navigator_dbt_assets(context: AssetExecutionContext, dbt: DbtCliResource):
        yield from dbt.cli(["build"], context=context).stream()

    return open_navigator_dbt_assets
