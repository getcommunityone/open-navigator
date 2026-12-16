"""Land OpenStreetMap data center building outlines in bronze (#2642).

    python -m ingestion.osm.data_center_footprints                  # one Overpass query + load
    python -m ingestion.osm.data_center_footprints --no-download    # load the cached response
    python -m ingestion.osm.data_center_footprints --dry-run        # parse and check, write nothing
    python -m ingestion.osm.data_center_footprints --dsn URL        # write somewhere other than the local warehouse

Source: OpenStreetMap ways and relations in the United States tagged ``building=data_center`` or
``telecom=data_center``, fetched with ONE Overpass API query per run (``OVERPASS_URL``), within its usage
policy: identified as ``open-navigator``, a single request with a long server timeout, never retried in a
loop. The data is ODbL: credit "© OpenStreetMap contributors" wherever an outline shows.

Each element lands as one row keyed by (osm_type, osm_id) with its outline as GeoJSON (a ``Polygon`` for a
closed way, a ``MultiPolygon`` for a multipolygon relation whose outer and inner members are closed rings),
its centroid, and its tags. A relation whose rings need joining from open way pieces is skipped and counted,
never guessed. ``first_seen_at`` is kept and ``last_seen_at`` moves to this run. Matching to
``data_center_site`` is dbt's job (``data_center_site_footprint``).

Buildings and their operators are businesses; nothing personal is stored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
CACHE_DIR = Path("data/cache/osm")
CACHE_FILE = "data_center_footprints.json"
TABLE = "bronze.bronze_osm_data_center_footprint"

QUERY = """[out:json][timeout:900];
area["ISO3166-1"="US"][admin_level=2]->.us;
(
  way["building"="data_center"](area.us);
  way["telecom"="data_center"](area.us);
  relation["building"="data_center"](area.us);
  relation["telecom"="data_center"](area.us);
);
out tags geom;
"""


class OverpassError(ValueError):
    """The response isn't the Overpass JSON this loader expects."""


Ring = list[list[float]]  # [[lon, lat], ...], first == last


def _ring(geometry: Any) -> Ring | None:
    """A closed ring from an Overpass ``geometry`` list, or None when it is open or too short."""
    if not isinstance(geometry, list):
        return None
    pts = [
        [float(p["lon"]), float(p["lat"])]
        for p in geometry
        if isinstance(p, dict) and "lat" in p and "lon" in p
    ]
    if len(pts) < 4 or pts[0] != pts[-1]:
        return None
    return pts


def _signed_area(ring: Ring) -> float:
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairwise(ring)) / 2.0


def ring_centroid(ring: Ring) -> tuple[float, float]:
    """The area centroid (lon, lat) of a closed ring; the vertex mean when the ring has no area."""
    a = _signed_area(ring)
    if abs(a) < 1e-15:
        n = len(ring) - 1
        return (sum(p[0] for p in ring[:-1]) / n, sum(p[1] for p in ring[:-1]) / n)
    cx = cy = 0.0
    for (x1, y1), (x2, y2) in pairwise(ring):
        cross = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    return (cx / (6 * a), cy / (6 * a))


def _point_in_ring(x: float, y: float, ring: Ring) -> bool:
    inside = False
    for (x1, y1), (x2, y2) in pairwise(ring):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def element_geometry(el: dict) -> tuple[dict, tuple[float, float]] | None:
    """(GeoJSON geometry, centroid) for a way or multipolygon relation; None when it can't be built exactly."""
    if el.get("type") == "way":
        ring = _ring(el.get("geometry"))
        if ring is None:
            return None
        return {"type": "Polygon", "coordinates": [ring]}, ring_centroid(ring)
    if el.get("type") == "relation":
        outers: list[Ring] = []
        inners: list[Ring] = []
        for m in el.get("members") or []:
            if m.get("type") != "way":
                continue
            ring = _ring(m.get("geometry"))
            if ring is None:
                return None  # needs joining from open pieces: skipped, never guessed
            (inners if m.get("role") == "inner" else outers).append(ring)
        if not outers:
            return None
        polys: list[list[Ring]] = [[o] for o in outers]
        for inner in inners:
            x, y = inner[0]
            for poly in polys:
                if _point_in_ring(x, y, poly[0]):
                    poly.append(inner)
                    break
        biggest = max(outers, key=lambda r: abs(_signed_area(r)))
        return {"type": "MultiPolygon", "coordinates": polys}, ring_centroid(biggest)
    return None


def parse_response(data: bytes) -> tuple[list[dict], Counter]:
    """The elements that carry a data center tag, and a count of those skipped by reason."""
    try:
        doc = json.loads(data)
    except json.JSONDecodeError as e:
        raise OverpassError(f"not JSON: {e}") from e
    if not isinstance(doc, dict) or not isinstance(doc.get("elements"), list):
        raise OverpassError("no 'elements' list: not an Overpass JSON response")
    if doc.get("remark") and "error" in str(doc["remark"]).lower():
        raise OverpassError("Overpass answered with an error remark")
    kept: list[dict] = []
    skipped: Counter = Counter()
    for el in doc["elements"]:
        tags = el.get("tags") or {}
        if el.get("type") not in ("way", "relation"):
            skipped["not_way_or_relation"] += 1
            continue
        if (
            tags.get("building") != "data_center"
            and tags.get("telecom") != "data_center"
        ):
            skipped["no_data_center_tag"] += 1
            continue
        if element_geometry(el) is None:
            skipped[
                "geometry_not_closed"
                if el["type"] == "way"
                else "relation_needs_ring_join"
            ] += 1
            continue
        kept.append(el)
    return kept, skipped


def bronze_rows(
    elements: list[dict], *, response_sha256: str, seen_at: datetime
) -> list[tuple]:
    """Insert tuples, one per (osm_type, osm_id); a later duplicate wins."""
    rows: dict[tuple[str, int], tuple] = {}
    for el in elements:
        built = element_geometry(el)
        if built is None:
            continue
        geom, (lon, lat) = built
        tags = el.get("tags") or {}
        key = (str(el["type"]), int(el["id"]))
        rows[key] = (
            key[0],
            key[1],
            tags.get("name"),
            tags.get("operator"),
            json.dumps(geom),
            float(lon),
            float(lat),
            json.dumps(tags, ensure_ascii=False, sort_keys=True),
            OVERPASS_URL,
            response_sha256,
            seen_at,
            seen_at,
        )
    return list(rows.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        osm_type          text             NOT NULL,
        osm_id            bigint           NOT NULL,
        name              text,
        operator          text,
        geometry_geojson  jsonb            NOT NULL,
        centroid_lon      double precision NOT NULL,
        centroid_lat      double precision NOT NULL,
        tags              jsonb            NOT NULL,
        source_url        text             NOT NULL,
        response_sha256   text             NOT NULL,
        first_seen_at     timestamptz      NOT NULL,
        last_seen_at      timestamptz      NOT NULL,
        PRIMARY KEY (osm_type, osm_id)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (osm_type, osm_id, name, operator, geometry_geojson, centroid_lon, centroid_lat, tags,
                         source_url, response_sha256, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (osm_type, osm_id) DO UPDATE SET
        name = EXCLUDED.name, operator = EXCLUDED.operator, geometry_geojson = EXCLUDED.geometry_geojson,
        centroid_lon = EXCLUDED.centroid_lon, centroid_lat = EXCLUDED.centroid_lat, tags = EXCLUDED.tags,
        source_url = EXCLUDED.source_url, response_sha256 = EXCLUDED.response_sha256,
        last_seen_at = EXCLUDED.last_seen_at
"""


def download(cache_dir: Path) -> Path:
    """One Overpass query, identified as open-navigator. No retry loop: a failure ends the run."""
    import httpx

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / CACHE_FILE
    with httpx.Client(timeout=960.0, headers={"User-Agent": USER_AGENT}) as client:
        resp = client.post(OVERPASS_URL, data={"data": QUERY})
        if resp.status_code in (403, 429):
            raise RuntimeError(
                f"Overpass answered {resp.status_code}; stop and try much later (usage policy)"
            )
        resp.raise_for_status()
    target.write_bytes(resp.content)
    logger.info("Overpass answered {:,} bytes", len(resp.content))
    return target


def _dsn(explicit: str | None = None) -> str:
    """``--dsn``, else a Postgres ``OPEN_NAVIGATOR_DATABASE_URL``/``DATABASE_URL``. Neon variables are never read."""
    if explicit and explicit.strip():
        return explicit.strip()
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "DATABASE_URL"):
        url = (os.environ.get(var) or "").strip()
        if url.startswith(("postgresql://", "postgres://")):
            return url
    raise RuntimeError(
        "No local database URL configured: pass --dsn or set OPEN_NAVIGATOR_DATABASE_URL"
    )


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Where the response is kept ({CACHE_DIR}).",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Load the cached response; send no query.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Parse and check, but don't write."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse).",
    )
    args = parser.parse_args(argv)

    path = args.cache_dir / CACHE_FILE if args.no_download else download(args.cache_dir)
    if not path.exists():
        logger.error("{} not found (run without --no-download)", path)
        return 2
    data = path.read_bytes()
    try:
        elements, skipped = parse_response(data)
    except OverpassError as e:
        logger.error(str(e))
        return 3
    sha = hashlib.sha256(data).hexdigest()
    rows = bronze_rows(elements, response_sha256=sha, seen_at=datetime.now(UTC))
    logger.info("{:,} outlines; skipped {}", len(rows), dict(skipped) or "none")
    if args.dry_run:
        logger.success("Dry run: response parsed; nothing written")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        execute_values(cur, UPSERT_SQL, rows, page_size=1000)
        conn.commit()
    logger.success(
        "Loaded {:,} OpenStreetMap data center outlines into {} (ODbL)",
        len(rows),
        TABLE,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
