"""
Turn parcel boundary GeoJSON into one small PMTiles map file with tippecanoe (#2612).

PMTiles is a single file of vector map tiles. It can sit on cheap static storage
(or be uploaded to ArcGIS Online) and be drawn by a free viewer such as MapLibre,
with no tile server and no database. Build it on your own machine; nothing here
touches Neon or Databricks.

``--public`` is the setting for anything that leaves this machine:

- every input must have a ``.source.json`` sidecar saying ``republish_allowed: yes``
  (written by ``scrapers.parcels.geometry``); otherwise the build stops;
- each parcel keeps only ``parcel_id``, ``situs_address`` and ``acreage``. Owner
  names, values and legal descriptions are dropped (AGENTS.md, "Privacy").

tippecanoe is a separate install (``brew install tippecanoe`` or build from
https://github.com/felt/tippecanoe); version 2.17 or later writes .pmtiles directly.

Usage:
    python -m scrapers.parcels.tiles data/cache/parcels/geometry/al_data_center_parcels.geojson \\
        -o data/cache/parcels/tiles/al_data_center_parcels.pmtiles --public
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.parcels.field_mappings import CANONICAL_ALIASES
from scrapers.parcels.geometry import sidecar_path

PUBLIC_FIELDS = ("parcel_id", "situs_address", "acreage")
ACREAGE_ALIASES = (
    "ACREAGE",
    "ACRES",
    "CALC_ACRES",
    "CALCACRES",
    "GIS_ACRES",
    "DEED_ACRES",
    "TOTAL_ACRES",
    "ACRE",
)
DEFAULT_LAYER = "parcels"
DEFAULT_MIN_ZOOM = 12
DEFAULT_MAX_ZOOM = 16


class NotPublishableError(RuntimeError):
    """An input has no record that its source allows republishing."""


def _alias_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for canonical in ("parcel_id", "situs_address"):
        lookup[canonical.upper()] = canonical
        for alias in CANONICAL_ALIASES.get(canonical, ()):
            lookup.setdefault(alias.upper(), canonical)
    lookup["ACREAGE"] = "acreage"
    for alias in ACREAGE_ALIASES:
        lookup.setdefault(alias.upper(), "acreage")
    return lookup


def public_properties(props: dict[str, Any] | None) -> dict[str, Any]:
    """Keep only the public fields, renamed to their canonical names."""
    lookup = _alias_lookup()
    out: dict[str, Any] = {}
    for key, value in (props or {}).items():
        canonical = lookup.get(str(key).upper())
        if canonical and canonical not in out and value not in (None, ""):
            out[canonical] = value
    return out


def check_publishable(inputs: list[Path]) -> None:
    """Raise unless every input's sidecar says the source allows republishing."""
    problems: list[str] = []
    for path in inputs:
        side = sidecar_path(path)
        if not side.is_file():
            problems.append(f"{path.name}: no {side.name}")
            continue
        record = json.loads(side.read_text(encoding="utf-8"))
        if str(record.get("republish_allowed", "unknown")).lower() != "yes":
            problems.append(
                f"{path.name}: republish_allowed={record.get('republish_allowed', 'unknown')} "
                f"({record.get('esri_endpoint', 'unknown source')})"
            )
    if problems:
        raise NotPublishableError(
            "Not cleared for a public map. Check each source's terms, then re-run geometry with "
            "--republish-allowed yes --license-url <terms page>:\n  "
            + "\n  ".join(problems)
        )


def write_public_copy(inputs: list[Path], workdir: Path) -> Path:
    """Write one GeoJSON with only public properties; returns its path."""
    features: list[dict[str, Any]] = []
    for path in inputs:
        data = json.loads(path.read_text(encoding="utf-8"))
        for feat in data.get("features") or []:
            features.append(
                {
                    "type": "Feature",
                    "geometry": feat.get("geometry"),
                    "properties": public_properties(feat.get("properties")),
                }
            )
    out = workdir / "public_parcels.geojson"
    out.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )
    return out


def tippecanoe_command(
    inputs: list[Path],
    output: Path,
    *,
    layer: str = DEFAULT_LAYER,
    min_zoom: int = DEFAULT_MIN_ZOOM,
    max_zoom: int = DEFAULT_MAX_ZOOM,
    exe: str = "tippecanoe",
) -> list[str]:
    """The tippecanoe call: one named layer, parcel zooms only, never drop a parcel silently at max zoom."""
    return [
        exe,
        "-o",
        str(output),
        "-l",
        layer,
        "-Z",
        str(min_zoom),
        "-z",
        str(max_zoom),
        "--drop-densest-as-needed",
        "--extend-zooms-if-still-dropping",
        "--force",
        *[str(p) for p in inputs],
    ]


def build_pmtiles(
    inputs: list[Path],
    output: Path,
    *,
    public: bool = False,
    layer: str = DEFAULT_LAYER,
    min_zoom: int = DEFAULT_MIN_ZOOM,
    max_zoom: int = DEFAULT_MAX_ZOOM,
) -> Path:
    exe = shutil.which("tippecanoe")
    if exe is None:
        raise FileNotFoundError(
            "tippecanoe is not installed. Install it (brew install tippecanoe, or build "
            "https://github.com/felt/tippecanoe) and re-run."
        )
    if public:
        check_publishable(inputs)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        sources = [write_public_copy(inputs, Path(tmp))] if public else inputs
        cmd = tippecanoe_command(
            sources, output, layer=layer, min_zoom=min_zoom, max_zoom=max_zoom, exe=exe
        )
        logger.info("Running: {}", " ".join(cmd))
        subprocess.run(cmd, check=True)
    logger.success("Wrote {} ({:,} bytes)", output, output.stat().st_size)
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a PMTiles parcel map from GeoJSON (#2612)."
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        type=Path,
        help="GeoJSON files from scrapers.parcels.geometry",
    )
    parser.add_argument(
        "-o", "--output", type=Path, required=True, help="Output .pmtiles path"
    )
    parser.add_argument(
        "--public", action="store_true", help="Licence check + public fields only"
    )
    parser.add_argument("--layer", default=DEFAULT_LAYER)
    parser.add_argument("--min-zoom", type=int, default=DEFAULT_MIN_ZOOM)
    parser.add_argument("--max-zoom", type=int, default=DEFAULT_MAX_ZOOM)
    args = parser.parse_args(argv)
    try:
        build_pmtiles(
            args.inputs,
            args.output,
            public=args.public,
            layer=args.layer,
            min_zoom=args.min_zoom,
            max_zoom=args.max_zoom,
        )
    except (NotPublishableError, FileNotFoundError) as exc:
        logger.error("{}", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
