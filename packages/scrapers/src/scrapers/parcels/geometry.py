"""
Download parcel boundaries (geometry) from a county or state Esri layer, for small areas.

The attribute harvester (``extract_parcel_attributes``) skips geometry to keep
transfers small. This module fetches boundaries only where we need them: around
one point (``--around``) or around many sites listed in a CSV (``--points-csv``,
for example data center locations). Output is WGS84 GeoJSON, written locally
under ``data/cache/parcels/geometry/``, plus a ``<output>.source.json`` sidecar
that records where the data came from and whether it may be republished (#2612).

Nothing here loads to Neon or Databricks. Turn the GeoJSON into a map file with
``python -m scrapers.parcels.tiles``.

Politeness (AGENTS.md, "Scraping"): requests identify as ``open-navigator``, go
one at a time with a pause, and a 403 or 429 stops the run instead of retrying.

Usage:
    python -m scrapers.parcels.geometry \\
        --url "https://services.arcgis.com/.../Parcels/FeatureServer/0" \\
        --around 33.2098,-87.5692 --radius-m 1500 \\
        -o data/cache/parcels/geometry/tuscaloosa_site.geojson

    python -m scrapers.parcels.geometry --url <layer> \\
        --points-csv data/cache/data_centers_al.csv --radius-m 1000 \\
        -o data/cache/parcels/geometry/al_data_center_parcels.geojson
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from loguru import logger

from scrapers.parcels.esri_endpoints import normalize_query_url

USER_AGENT = "open-navigator (+https://github.com/getcommunityone/open-navigator)"
DEFAULT_CHUNK_SIZE = 1000
DEFAULT_THROTTLE_SEC = 1.0
DEFAULT_TIMEOUT_SEC = 60
DEFAULT_RADIUS_M = 1000.0
TRANSIENT_RETRIES = 3
LICENSE_FIELDS = ("license_status", "license_url", "republish_allowed")

# Meters per degree of latitude (mean); longitude shrinks with cos(latitude).
_M_PER_DEG_LAT = 111_320.0


class SourceRefusedError(RuntimeError):
    """The server said stop (403 or 429). We stop; we do not retry harder."""


def bbox_around(
    lat: float, lon: float, radius_m: float
) -> tuple[float, float, float, float]:
    """Return (xmin, ymin, xmax, ymax) in WGS84 degrees for a square around a point."""
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError(f"Not a valid latitude/longitude: {lat}, {lon}")
    if radius_m <= 0:
        raise ValueError("radius_m must be positive")
    dlat = radius_m / _M_PER_DEG_LAT
    cos_lat = max(math.cos(math.radians(lat)), 1e-6)
    dlon = radius_m / (_M_PER_DEG_LAT * cos_lat)
    return (lon - dlon, lat - dlat, lon + dlon, lat + dlat)


def read_points_csv(path: Path) -> list[tuple[float, float]]:
    """Read latitude/longitude pairs from a CSV with ``latitude`` and ``longitude`` columns."""
    points: list[tuple[float, float]] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        cols = {c.lower(): c for c in (reader.fieldnames or [])}
        lat_col = cols.get("latitude") or cols.get("lat")
        lon_col = cols.get("longitude") or cols.get("lon") or cols.get("lng")
        if not lat_col or not lon_col:
            raise ValueError(f"{path} needs latitude and longitude columns")
        for row in reader:
            try:
                points.append((float(row[lat_col]), float(row[lon_col])))
            except (TypeError, ValueError):
                continue
    return points


def _get(
    url: str, params: dict[str, Any], timeout: int, session: requests.Session
) -> dict[str, Any]:
    last: Exception | None = None
    for attempt in range(1, TRANSIENT_RETRIES + 1):
        try:
            resp = session.get(
                url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT}
            )
        except (
            requests.RequestException
        ) as exc:  # network blip: retry a few times, slowly
            last = exc
            time.sleep(min(5 * attempt, 20))
            continue
        if resp.status_code in (403, 429):
            raise SourceRefusedError(
                f"{resp.status_code} from {url}; stopping as the scraping rules require"
            )
        if resp.status_code >= 500:
            last = RuntimeError(f"HTTP {resp.status_code} from {url}")
            time.sleep(min(5 * attempt, 20))
            continue
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and "error" in data:
            err = data["error"]
            raise RuntimeError(
                err.get("message", err) if isinstance(err, dict) else err
            )
        return data
    raise RuntimeError(f"Failed after {TRANSIENT_RETRIES} tries: {url}") from last


def fetch_parcel_features(
    layer_url: str,
    *,
    bbox: tuple[float, float, float, float] | None = None,
    where: str = "1=1",
    out_fields: str = "*",
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    throttle_sec: float = DEFAULT_THROTTLE_SEC,
    timeout_sec: int = DEFAULT_TIMEOUT_SEC,
    max_records: int | None = None,
    session: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Page through an Esri layer and return GeoJSON features in WGS84."""
    query_url = normalize_query_url(layer_url)
    session = session or requests.Session()
    params: dict[str, Any] = {
        "where": where,
        "outFields": out_fields,
        "returnGeometry": "true",
        "outSR": 4326,
        "f": "geojson",
    }
    if bbox is not None:
        params.update(
            {
                "geometry": ",".join(f"{v:.7f}" for v in bbox),
                "geometryType": "esriGeometryEnvelope",
                "inSR": 4326,
                "spatialRel": "esriSpatialRelIntersects",
            }
        )

    features: list[dict[str, Any]] = []
    offset = 0
    while True:
        page_cap = (
            chunk_size
            if max_records is None
            else min(chunk_size, max_records - len(features))
        )
        if page_cap <= 0:
            break
        data = _get(
            query_url,
            {**params, "resultOffset": offset, "resultRecordCount": page_cap},
            timeout_sec,
            session,
        )
        page = data.get("features") or []
        features.extend(page)
        logger.info("Fetched {} boundaries (total {:,})", len(page), len(features))
        exceeded = bool(
            data.get("exceededTransferLimit")
            or (data.get("properties") or {}).get("exceededTransferLimit")
        )
        if not page or (not exceeded and len(page) < page_cap):
            break
        offset += len(page)
        if throttle_sec > 0:
            time.sleep(throttle_sec)
    return features


def _feature_key(feature: dict[str, Any]) -> str:
    fid = feature.get("id")
    if fid is not None:
        return f"id:{fid}"
    return "geom:" + json.dumps(feature.get("geometry"), sort_keys=True)


def write_geojson(
    features: list[dict[str, Any]],
    output: Path,
    *,
    source: dict[str, Any],
) -> Path:
    """Write a FeatureCollection and its ``.source.json`` sidecar. Returns the sidecar path."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )
    sidecar = sidecar_path(output)
    record = {"feature_count": len(features), **source}
    for field in LICENSE_FIELDS:
        record.setdefault(field, "unknown")
    sidecar.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return sidecar


def sidecar_path(geojson_path: Path) -> Path:
    return geojson_path.with_name(geojson_path.name + ".source.json")


def download_boundaries(
    layer_url: str,
    output: Path,
    *,
    points: list[tuple[float, float]] | None = None,
    radius_m: float = DEFAULT_RADIUS_M,
    where: str = "1=1",
    out_fields: str = "*",
    max_records: int | None = None,
    throttle_sec: float = DEFAULT_THROTTLE_SEC,
    license_status: str = "unknown",
    license_url: str = "",
    republish_allowed: str = "unknown",
    session: requests.Session | None = None,
) -> int:
    """Fetch boundaries around each point (or the whole layer if no points), de-duplicated."""
    session = session or requests.Session()
    boxes: list[tuple[float, float, float, float] | None] = (
        [bbox_around(lat, lon, radius_m) for lat, lon in points] if points else [None]
    )
    seen: set[str] = set()
    features: list[dict[str, Any]] = []
    for i, box in enumerate(boxes, 1):
        if len(boxes) > 1:
            logger.info("Site {}/{}", i, len(boxes))
        for feat in fetch_parcel_features(
            layer_url,
            bbox=box,
            where=where,
            out_fields=out_fields,
            max_records=max_records,
            throttle_sec=throttle_sec,
            session=session,
        ):
            key = _feature_key(feat)
            if key not in seen:
                seen.add(key)
                features.append(feat)
    write_geojson(
        features,
        output,
        source={
            "esri_endpoint": layer_url,
            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "where": where,
            "bbox": [list(b) for b in boxes if b is not None],
            "radius_m": radius_m if points else None,
            "license_status": license_status,
            "license_url": license_url,
            "republish_allowed": republish_allowed,
        },
    )
    logger.success("Wrote {:,} parcel boundaries to {}", len(features), output)
    return len(features)


def _parse_point(text: str) -> tuple[float, float]:
    try:
        lat_s, lon_s = text.split(",")
        return float(lat_s), float(lon_s)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "use lat,lon, for example 33.2098,-87.5692"
        ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download parcel boundaries near chosen places (#2612)."
    )
    parser.add_argument("--url", required=True, help="Esri layer root or /query URL")
    parser.add_argument(
        "-o", "--output", type=Path, required=True, help="Output .geojson path"
    )
    where_group = parser.add_mutually_exclusive_group()
    where_group.add_argument("--around", type=_parse_point, help="lat,lon of one place")
    where_group.add_argument(
        "--points-csv", type=Path, help="CSV with latitude and longitude columns"
    )
    parser.add_argument(
        "--radius-m",
        type=float,
        default=DEFAULT_RADIUS_M,
        help="Half-width of the box, meters",
    )
    parser.add_argument("--where", default="1=1", help="Esri SQL where clause")
    parser.add_argument("--out-fields", default="*")
    parser.add_argument(
        "--max-records", type=int, default=None, help="Cap per site (smoke tests)"
    )
    parser.add_argument("--throttle", type=float, default=DEFAULT_THROTTLE_SEC)
    parser.add_argument(
        "--whole-layer",
        action="store_true",
        help="Allow a download with no place filter",
    )
    parser.add_argument(
        "--license-status", default="unknown", help="open / restricted / unknown"
    )
    parser.add_argument("--license-url", default="")
    parser.add_argument(
        "--republish-allowed", default="unknown", choices=("yes", "no", "unknown")
    )
    args = parser.parse_args(argv)

    points: list[tuple[float, float]] | None = None
    if args.around:
        points = [args.around]
    elif args.points_csv:
        points = read_points_csv(args.points_csv)
        if not points:
            parser.error(f"No usable latitude/longitude rows in {args.points_csv}")
    elif not args.whole_layer and args.where == "1=1":
        parser.error(
            "Pick --around, --points-csv or a --where filter; add --whole-layer to download everything"
        )

    try:
        download_boundaries(
            args.url,
            args.output,
            points=points,
            radius_m=args.radius_m,
            where=args.where,
            out_fields=args.out_fields,
            max_records=args.max_records,
            throttle_sec=args.throttle,
            license_status=args.license_status,
            license_url=args.license_url,
            republish_allowed=args.republish_allowed,
        )
    except SourceRefusedError as exc:
        logger.error("{}", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
