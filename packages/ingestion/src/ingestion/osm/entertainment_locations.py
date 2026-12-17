"""Land OpenStreetMap music venues, arenas and parks in bronze, from a local bulk extract (#3978).

    python -m ingestion.osm.entertainment_locations --extract PATH                 # dry run: parse, classify, count
    python -m ingestion.osm.entertainment_locations --extract PATH --state AL      # only features tagged addr:state=AL
    python -m ingestion.osm.entertainment_locations --extract PATH --write         # upsert into bronze

Source: a local OpenStreetMap bulk extract (the one ``ingestion.osm.layercake`` writes, or a Geofabrik state file filtered and exported with
``osmium export --add-unique-id=type_id``), read as GeoJSON (a FeatureCollection, or one feature per line in
``.geojsonseq`` / ``.jsonl`` / ``.ndjson``). This module never calls Overpass or any live query service and
never downloads anything. The data is ODbL: credit "© OpenStreetMap contributors" wherever a place shows.

Tag rules (first match wins; a feature without a ``name`` is skipped, as is one marked ``access=private|no``):

* ``music_venue``: ``amenity=music_venue``; ``amenity=concert_hall``; ``amenity=theatre`` only when it is an
  amphitheater (``theatre:type`` of amphi/amphitheatre/amphitheater, or a name that says so) or carries concert or music tags
  (``theatre:genre`` or ``theatre:type`` mentioning concert or music). A plain playhouse is not a music venue.
* ``arena_or_stadium``: ``leisure=stadium``, ``building=stadium``, ``amenity=arena``.
* ``park``: ``leisure=park``.

Each place lands once, keyed by (osm_type, osm_id), with a point (the feature's point, or the area centroid of
its outline). ``first_seen_at`` is kept and ``last_seen_at`` moves to this run. Jurisdiction and state matching
is dbt's job (the ``entertainment_location`` mart). dbt shows only the newest load, so every ``--write`` must be
a whole-country extract; ``--state`` is for dry runs and is refused with ``--write``. Venues and parks are places, not people; nothing
personal is stored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.osm.data_center_footprints import ring_centroid

TABLE = "bronze.bronze_osm_entertainment_location"
CREDIT = "© OpenStreetMap contributors (ODbL)"
OSM_URL = "https://www.openstreetmap.org"

MUSIC_VENUE = "music_venue"
ARENA_OR_STADIUM = "arena_or_stadium"
PARK = "park"

_AMPHI = {"amphi", "amphitheatre", "amphitheater"}
_KEPT_TAGS = (
    "name",
    "amenity",
    "leisure",
    "building",
    "theatre:type",
    "theatre:genre",
    "operator",
    "website",
    "wikidata",
    "capacity",
    "access",
    "addr:city",
    "addr:state",
)
_SEQ_SUFFIXES = {".geojsonseq", ".jsonl", ".ndjson"}
_TYPE_PREFIX = {"n": "node", "w": "way", "r": "relation"}


def _theatre_is_concert(tags: dict[str, str]) -> bool:
    # The bulk file has no theatre:type, and mappers often leave it off: "Andrews Amphitheater" says it itself.
    if "amphithea" in (tags.get("name") or "").lower():
        return True
    ttype = (tags.get("theatre:type") or "").lower()
    if ttype in _AMPHI:
        return True
    text = f"{ttype};{(tags.get('theatre:genre') or '').lower()}"
    return "concert" in text or "music" in text


def classify(tags: dict[str, str]) -> str | None:
    """The ``location_kind`` for a feature's tags, or None when it isn't a place this layer shows."""
    if not (tags.get("name") or "").strip():
        return None
    if (tags.get("access") or "").lower() in {"private", "no"}:
        return None
    amenity = tags.get("amenity")
    if amenity in {"music_venue", "concert_hall"}:
        return MUSIC_VENUE
    if amenity == "theatre" and _theatre_is_concert(tags):
        return MUSIC_VENUE
    if (
        tags.get("leisure") == "stadium"
        or tags.get("building") == "stadium"
        or amenity == "arena"
    ):
        return ARENA_OR_STADIUM
    if tags.get("leisure") == "park":
        return PARK
    return None


def _osm_ref(feature: dict) -> tuple[str, int] | None:
    """(osm_type, osm_id) from a feature id such as ``w123``, ``way/123``, or ``@type``/``@id`` properties."""
    props = feature.get("properties") or {}
    raw = feature.get("id", props.get("@id"))
    typ = props.get("@type")
    if raw is None:
        return None
    s = str(raw)
    try:
        if "/" in s:
            typ, num = s.split("/", 1)
            return (typ, int(num)) if typ in _TYPE_PREFIX.values() else None
        if s[:1] in _TYPE_PREFIX and s[1:].lstrip("-").isdigit():
            return _TYPE_PREFIX[s[0]], int(s[1:])
        if (
            s[:1] == "a" and s[1:].isdigit()
        ):  # osmium area id: even = way, odd = relation
            n = int(s[1:])
            return ("way", n // 2) if n % 2 == 0 else ("relation", (n - 1) // 2)
        if typ in _TYPE_PREFIX.values() and s.isdigit():
            return typ, int(s)
    except ValueError:
        return None
    return None


def _ring_ok(ring: Any) -> bool:
    return isinstance(ring, list) and len(ring) >= 4 and ring[0] == ring[-1]


def feature_point(geometry: Any) -> tuple[float, float] | None:
    """(lon, lat) for a Point, or the area centroid of a Polygon / MultiPolygon outline. None if unusable."""
    if not isinstance(geometry, dict):
        return None
    kind, coords = geometry.get("type"), geometry.get("coordinates")
    try:
        if kind == "Point":
            return float(coords[0]), float(coords[1])
        if kind == "Polygon" and _ring_ok(coords[0]):
            return ring_centroid([[float(x), float(y)] for x, y in coords[0]])
        if kind == "MultiPolygon":
            best: tuple[float, tuple[float, float]] | None = None
            for poly in coords:
                if not _ring_ok(poly[0]):
                    continue
                ring = [[float(x), float(y)] for x, y in poly[0]]
                area = abs(
                    sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairwise(ring))
                )
                if best is None or area > best[0]:
                    best = (area, ring_centroid(ring))
            return best[1] if best else None
    except (TypeError, ValueError, IndexError, ZeroDivisionError):
        return None
    return None


def iter_features(path: Path) -> Iterator[dict]:
    """Features from a GeoJSON FeatureCollection, or one-feature-per-line GeoJSON sequences."""
    if path.suffix.lower() in _SEQ_SUFFIXES:
        with path.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip().lstrip("\x1e")
                if line:
                    yield json.loads(line)
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and data.get("type") == "FeatureCollection":
        yield from data.get("features") or []
    else:
        raise ValueError(f"{path} is not a GeoJSON FeatureCollection")


def place_row(feature: dict, *, state: str | None = None) -> dict | None:
    """One place from one feature, or None when it is unnamed, off-layer, unlocatable or off the state."""
    tags = {
        k: str(v) for k, v in (feature.get("properties") or {}).items() if v is not None
    }
    kind = classify(tags)
    ref = _osm_ref(feature)
    point = feature_point(feature.get("geometry"))
    if kind is None or ref is None or point is None:
        return None
    if state and (tags.get("addr:state") or "").upper() != state.upper():
        return None
    lon, lat = point
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    osm_type, osm_id = ref
    return {
        "osm_type": osm_type,
        "osm_id": osm_id,
        "entertainment_location_id": f"osm:{osm_type}/{osm_id}",
        "name": tags["name"].strip(),
        "location_kind": kind,
        "latitude": lat,
        "longitude": lon,
        "source_url": f"{OSM_URL}/{osm_type}/{osm_id}",
        "tags": {k: tags[k] for k in _KEPT_TAGS if k in tags},
    }


def build_places(features: Iterator[dict], *, state: str | None = None) -> list[dict]:
    """Classified places, one per (osm_type, osm_id); a repeated feature keeps its last occurrence."""
    places: dict[tuple[str, int], dict] = {}
    for f in features:
        row = place_row(f, state=state)
        if row:
            places[(row["osm_type"], row["osm_id"])] = row
    return list(places.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        osm_type        text             NOT NULL,
        osm_id          bigint           NOT NULL,
        name            text             NOT NULL,
        location_kind   text             NOT NULL,
        latitude        double precision NOT NULL,
        longitude       double precision NOT NULL,
        tags            jsonb            NOT NULL,
        source_url      text             NOT NULL,
        extract_name    text             NOT NULL,
        extract_sha256  text             NOT NULL,
        first_seen_at   timestamptz      NOT NULL,
        last_seen_at    timestamptz      NOT NULL,
        PRIMARY KEY (osm_type, osm_id)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (osm_type, osm_id, name, location_kind, latitude, longitude, tags, source_url,
                         extract_name, extract_sha256, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (osm_type, osm_id) DO UPDATE SET
        name = EXCLUDED.name, location_kind = EXCLUDED.location_kind, latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude, tags = EXCLUDED.tags, source_url = EXCLUDED.source_url,
        extract_name = EXCLUDED.extract_name, extract_sha256 = EXCLUDED.extract_sha256,
        last_seen_at = EXCLUDED.last_seen_at
"""


def bronze_rows(
    places: list[dict], *, extract_name: str, extract_sha256: str, seen_at: datetime
) -> list[tuple]:
    """Tuples in UPSERT_SQL column order."""
    return [
        (
            p["osm_type"],
            p["osm_id"],
            p["name"],
            p["location_kind"],
            p["latitude"],
            p["longitude"],
            json.dumps(p["tags"], ensure_ascii=False, sort_keys=True),
            p["source_url"],
            extract_name,
            extract_sha256,
            seen_at,
            seen_at,
        )
        for p in places
    ]


def write_rows(conn: Any, rows: list[tuple]) -> int:
    """Create the table if needed and upsert ``rows`` on an open psycopg2 connection; returns the row count."""
    from psycopg2.extras import execute_values

    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        if rows:
            execute_values(cur, UPSERT_SQL, rows, page_size=1000)
    conn.commit()
    return len(rows)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--extract",
        type=Path,
        required=True,
        help="Local GeoJSON extract (no download).",
    )
    parser.add_argument(
        "--state",
        default="",
        help="Dry run only: keep features tagged addr:state=ST.",
    )
    parser.add_argument(
        "--write", action="store_true", help="Upsert into bronze (default: dry run)."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse).",
    )
    args = parser.parse_args(argv)

    if args.write and args.state:
        logger.error(
            "--state can't be used with --write: dbt shows only the newest load, so one state would replace the country"
        )
        return 2
    if not args.extract.exists():
        logger.error("{} not found", args.extract)
        return 2
    try:
        places = build_places(iter_features(args.extract), state=args.state or None)
    except (ValueError, json.JSONDecodeError) as e:
        logger.error("Unreadable extract: {}", e)
        return 3
    counts: dict[str, int] = {}
    for p in places:
        counts[p["location_kind"]] = counts.get(p["location_kind"], 0) + 1
    logger.info("{:,} places by kind: {}", len(places), counts or "none")
    if not args.write:
        logger.success("Dry run: extract parsed; nothing written")
        return 0

    import psycopg2

    rows = bronze_rows(
        places,
        extract_name=args.extract.name,
        extract_sha256=_sha256(args.extract),
        seen_at=datetime.now(UTC),
    )
    with psycopg2.connect(_dsn(args.dsn)) as conn:
        write_rows(conn, rows)
    logger.success("Loaded {:,} places into {} ({})", len(rows), TABLE, CREDIT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
