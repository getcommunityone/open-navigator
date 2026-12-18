"""
Plan a parcel layer for ArcGIS Online (#2854). This slice is ``--dry-run`` only: it never uploads.

What a dry run checks and prints, for one cleared parcel GeoJSON:

- the licence gate: the input's ``.source.json`` sidecar must say ``republish_allowed: yes`` (the same gate as
  ``python -m scrapers.parcels.tiles --public``); otherwise it stops;
- the fields that would be published: only ``parcel_id``, ``situs_address`` and ``acreage``, plus ``source`` and
  ``fetched_at`` from the sidecar. Owner names, values and legal descriptions are dropped (AGENTS.md, "Privacy");
- the ArcGIS item: title, tags, and a description that credits the source with its licence and a link back, and says
  the data isn't from Regrid.

Uploading waits on the Esri Nonprofit Program (#2859) and on the owner's yes before any publish that spends ArcGIS
credits, so a run without ``--dry-run`` stops with exit code 2. Credentials, when that step is built, come from
``.env`` and are never logged.

Usage:
    python -m scrapers.parcels.arcgis --input data/cache/parcels/geometry/al_data_center_parcels.geojson \\
        --item-title "Alabama data center parcels (open)" --dry-run
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.parcels.geometry import sidecar_path
from scrapers.parcels.tiles import (
    PUBLIC_FIELDS,
    NotPublishableError,
    check_publishable,
    public_properties,
)

PUBLISHED_FIELDS = (*PUBLIC_FIELDS, "source", "fetched_at")
DEFAULT_TAGS = ("parcels", "open data", "CommunityOne Navigator", "CommunityOne")
NOT_REGRID = (
    "This layer is built from public government sources by CommunityOne Navigator. "
    "It is not Regrid data and is not derived from Regrid's layers."
)
UPLOAD_NOT_BUILT = (
    "Uploading to ArcGIS Online isn't built yet: it waits on the Esri Nonprofit Program (#2859) and the owner's yes "
    "before any publish that spends credits. Re-run with --dry-run to check the file."
)


def read_sidecar(path: Path) -> dict[str, Any]:
    side = sidecar_path(path)
    if not side.is_file():
        return {}
    return json.loads(side.read_text(encoding="utf-8"))


def published_feature(feature: dict[str, Any], *, source: str, fetched_at: str) -> dict[str, Any]:
    """One feature as it would be published: geometry, the three public fields, and where it came from."""
    props = public_properties(feature.get("properties"))
    props["source"] = source
    props["fetched_at"] = fetched_at
    return {"type": "Feature", "geometry": feature.get("geometry"), "properties": props}


def item_description(sidecar: dict[str, Any]) -> str:
    """The ArcGIS item description: the source, its licence with a link, and the not-Regrid line."""
    source = str(sidecar.get("esri_endpoint") or "").strip() or "unknown source"
    licence = str(sidecar.get("license_status") or "").strip() or "unknown"
    licence_url = str(sidecar.get("license_url") or "").strip()
    fetched = str(sidecar.get("fetched_at") or "").strip() or "unknown date"
    licence_part = f"{licence} ({licence_url})" if licence_url else licence
    return (
        f"Parcel boundaries with parcel ID, site address and acreage only. "
        f"Source: {source}, fetched {fetched}. Licence: {licence_part}; republishing is allowed by the source's "
        f"terms. {NOT_REGRID} Owner names and values are not included."
    )


def plan(input_path: Path, item_title: str) -> dict[str, Any]:
    """Everything a publish would send, without sending it. Raises ``NotPublishableError`` past the licence gate."""
    check_publishable([input_path])
    sidecar = read_sidecar(input_path)
    data = json.loads(input_path.read_text(encoding="utf-8"))
    source = str(sidecar.get("esri_endpoint") or "")
    fetched_at = str(sidecar.get("fetched_at") or "")
    features = [published_feature(f, source=source, fetched_at=fetched_at) for f in data.get("features") or []]
    fields = sorted({k for f in features for k in f["properties"]})
    extra = [k for k in fields if k not in PUBLISHED_FIELDS]
    if extra:  # public_properties should make this impossible; keep the check as the last guard
        raise NotPublishableError(f"fields outside the public set: {extra}")
    return {
        "title": item_title,
        "type": "GeoJson",
        "tags": list(DEFAULT_TAGS),
        "description": item_description(sidecar),
        "license_url": str(sidecar.get("license_url") or ""),
        "feature_count": len(features),
        "fields": fields,
        "features": features,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, required=True, help="Cleared parcel .geojson with its .source.json")
    parser.add_argument("--item-title", required=True, help="Title of the ArcGIS Online item")
    parser.add_argument("--dry-run", action="store_true", help="Check and print the plan; upload nothing")
    parser.add_argument("--output", type=Path, default=None, help="Dry run: also write the public GeoJSON here")
    args = parser.parse_args(argv)

    if not args.dry_run:
        logger.error(UPLOAD_NOT_BUILT)
        return 2
    try:
        item = plan(args.input, args.item_title)
    except NotPublishableError as exc:
        logger.error("{}", exc)
        return 1
    logger.info("Title: {}", item["title"])
    logger.info("Tags: {}", ", ".join(item["tags"]))
    logger.info("Description: {}", item["description"])
    logger.info("Fields: {}", ", ".join(item["fields"]) or "(none)")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps({"type": "FeatureCollection", "features": item["features"]}), encoding="utf-8"
        )
        logger.info("Wrote the public copy to {}", args.output)
    logger.success("[dry-run] {:,} parcels would be published; nothing was uploaded", item["feature_count"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
