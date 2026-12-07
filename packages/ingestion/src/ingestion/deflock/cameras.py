"""Land DeFlock's license plate reader (ALPR) camera locations in bronze (#2225).

    python -m ingestion.deflock.cameras                  # download + load
    python -m ingestion.deflock.cameras --no-download    # load the cached file
    python -m ingestion.deflock.cameras --dry-run        # parse and check, write nothing
    python -m ingestion.deflock.cameras --dsn URL        # write somewhere other than the local warehouse

Source: DeFlock (https://deflock.org/) maps automated license plate readers (Flock Safety and
other brands) as OpenStreetMap elements tagged ``surveillance:type=ALPR``. Its map publishes
the whole set as one GeoJSON file, ``FEED_URL``. The data is OpenStreetMap-derived and licensed
ODbL: credit "© OpenStreetMap contributors" and DeFlock wherever it shows. Every row keeps its
OSM type, id and version, so it can be traced back to the element on openstreetmap.org.

One download per run, identified as ``open-navigator``. Each feature lands as raw JSONB keyed
by (osm_type, osm_id). ``first_seen_at`` is kept and ``last_seen_at`` moves to this run, so a
camera that leaves a newer file keeps its old ``last_seen_at`` and dbt can mark it no longer
listed instead of dropping it. dbt does all typing (``stg_deflock_alpr_camera``).

A file far shorter than the last load (under ``--min-ratio`` of it) is refused as a likely
truncated download; pass ``--force`` to load it anyway.

Cameras are fixed public infrastructure. The ``operator`` tag names an agency or business,
never a private person; nothing personal is stored.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

FEED_URL = "https://data.dontgetflocked.com/cameras.geojson.gz"
CACHE_DIR = Path("data/cache/deflock")
CACHE_FILE = "cameras.geojson"
TABLE = "bronze.bronze_deflock_alpr_camera"
USER_AGENT = (
    "open-navigator (civic data; https://github.com/getcommunityone/open-navigator)"
)
OSM_TYPES = ("node", "way", "relation")


class FeedError(ValueError):
    """The file isn't the GeoJSON this loader expects."""


def parse_features(data: bytes) -> list[dict]:
    """The file's point features; raises FeedError if it isn't a FeatureCollection of points with OSM ids."""
    try:
        doc = json.loads(data)
    except json.JSONDecodeError as e:
        raise FeedError(f"not JSON: {e}") from e
    if not isinstance(doc, dict) or doc.get("type") != "FeatureCollection":
        raise FeedError("not a GeoJSON FeatureCollection")
    features = doc.get("features") or []
    if not features:
        raise FeedError("FeatureCollection has no features")
    good = []
    for f in features:
        props = f.get("properties") or {}
        geom = f.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if props.get("osmType") not in OSM_TYPES or props.get("osmId") is None:
            continue
        if geom.get("type") != "Point" or len(coords) < 2:
            continue
        good.append(f)
    if len(good) < len(features) * 0.9:
        raise FeedError(
            f"only {len(good):,} of {len(features):,} features have osmType/osmId and a Point; "
            "DeFlock may have changed the file. Update ingestion.deflock.cameras and stg_deflock_alpr_camera."
        )
    return good


def bronze_rows(
    features: list[dict], *, file_sha256: str, seen_at: datetime
) -> list[tuple]:
    """Insert tuples, one per (osm_type, osm_id); a later duplicate in the file wins."""
    rows: dict[tuple[str, int], tuple] = {}
    for f in features:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"][:2]
        key = (p["osmType"], int(p["osmId"]))
        rows[key] = (
            key[0],
            key[1],
            p.get("osmVersion"),
            p.get("osmTimestamp"),
            float(lon),
            float(lat),
            FEED_URL,
            file_sha256,
            json.dumps(f, ensure_ascii=False),
            seen_at,
            seen_at,
        )
    return list(rows.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        osm_type       text             NOT NULL,
        osm_id         bigint           NOT NULL,
        osm_version    integer,
        osm_timestamp  timestamptz,
        longitude      double precision NOT NULL,
        latitude       double precision NOT NULL,
        source_url     text             NOT NULL,
        file_sha256    text             NOT NULL,
        record         jsonb            NOT NULL,
        first_seen_at  timestamptz      NOT NULL,
        last_seen_at   timestamptz      NOT NULL,
        PRIMARY KEY (osm_type, osm_id)
    );
    CREATE INDEX IF NOT EXISTS ix_bronze_deflock_alpr_camera_last_seen ON {TABLE} (last_seen_at);
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (osm_type, osm_id, osm_version, osm_timestamp, longitude, latitude,
                         source_url, file_sha256, record, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (osm_type, osm_id) DO UPDATE SET
        osm_version = EXCLUDED.osm_version, osm_timestamp = EXCLUDED.osm_timestamp,
        longitude = EXCLUDED.longitude, latitude = EXCLUDED.latitude,
        source_url = EXCLUDED.source_url, file_sha256 = EXCLUDED.file_sha256,
        record = EXCLUDED.record, last_seen_at = EXCLUDED.last_seen_at
"""

LISTED_SQL = f"SELECT count(*) FROM {TABLE} WHERE last_seen_at = (SELECT max(last_seen_at) FROM {TABLE})"


def too_short_ok(rows: int, listed: int, min_ratio: float, force: bool = False) -> bool:
    """True when a file with ``rows`` cameras may replace a load that lists ``listed``."""
    return force or listed == 0 or rows >= listed * min_ratio


def download(cache_dir: Path) -> Path:
    import httpx

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / CACHE_FILE
    with httpx.Client(
        timeout=180.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
    ) as client:
        resp = client.get(
            FEED_URL
        )  # served with Content-Encoding: gzip; httpx decodes it
        resp.raise_for_status()
    target.write_bytes(resp.content)
    logger.info("Downloaded {} ({:,} bytes)", FEED_URL, len(resp.content))
    return target


def _dsn(explicit: str | None = None) -> str:
    """``--dsn``, else a Postgres ``OPEN_NAVIGATOR_DATABASE_URL``/``DATABASE_URL``. Neon variables are never read (#441)."""
    if explicit and explicit.strip():
        return explicit.strip()
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "DATABASE_URL"):
        url = (os.environ.get(var) or "").strip()
        if url.startswith(("postgresql://", "postgres://")):
            return url
    raise RuntimeError(
        "No local database URL configured: pass --dsn or set OPEN_NAVIGATOR_DATABASE_URL "
        "(or a Postgres DATABASE_URL). Neon variables are never read."
    )


def _host(dsn: str) -> str:
    from urllib.parse import urlsplit

    parts = urlsplit(dsn)
    return f"{parts.hostname or '?'}:{parts.port or 5432}{parts.path or ''}"


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Where the file is kept (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Load the cached file instead of downloading.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Parse and check, but don't write."
    )
    parser.add_argument(
        "--min-ratio",
        type=float,
        default=0.5,
        help="Refuse a file shorter than this share of the last load.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Load even a file far shorter than the last load.",
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    path = args.cache_dir / CACHE_FILE if args.no_download else download(args.cache_dir)
    if not path.exists():
        logger.error("{} not found (run without --no-download)", path)
        return 2
    data = path.read_bytes()
    try:
        features = parse_features(data)
    except FeedError as e:
        logger.error(str(e))
        return 3
    sha = hashlib.sha256(data).hexdigest()
    rows = bronze_rows(features, file_sha256=sha, seen_at=datetime.now(UTC))
    logger.info("{}: {:,} cameras (sha256 {})", path.name, len(rows), sha[:12])

    if args.dry_run:
        logger.success("Dry run: file parsed; nothing written")
        return 0

    dsn = _dsn(args.dsn)
    logger.info("Writing bronze to {}", _host(dsn))
    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        cur.execute(LISTED_SQL)
        listed = cur.fetchone()[0]
        if not too_short_ok(len(rows), listed, args.min_ratio, args.force):
            logger.error(
                "File has {:,} cameras but the last load listed {:,}; likely truncated. Use --force to load it.",
                len(rows),
                listed,
            )
            return 4
        execute_values(cur, UPSERT_SQL, rows, page_size=2000)
        conn.commit()
    logger.success(
        "Loaded {:,} DeFlock ALPR cameras into {} (ODbL; credit OpenStreetMap contributors and DeFlock)",
        len(rows),
        TABLE,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
