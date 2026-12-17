"""Land Census block group polygons in bronze (#4216, MAP-5.1).

    python -m ingestion.census.block_groups --dry-run
    python -m ingestion.census.block_groups

A block group is the smallest area the Census publishes as a national boundary file: about 600 to 3,000 people. A reader who
follows their neighborhood saves one block group id and nothing finer (``privacy-and-data-ethics.md``).

Source: U.S. Census Bureau cartographic boundary file, 1:500k, public domain:
https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_bg_500k.zip, read as downloaded from
``data/cache/census/block_groups/<year>/``. Rows are upserted on (geoid, vintage) in batches, so a re-run changes nothing.

The file names no state, only its FIPS code: ``state_code`` comes from ``core_lib.jurisdictions.state_fips``.
Like ``ingestion.census.boundaries`` the NAD83 file is stored as SRID 4326 (about a metre apart).
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

from core_lib.jurisdictions.state_fips import state_code_for_geoid
from loguru import logger

from ingestion.census.boundaries import _dsn

CACHE_ROOT = Path("data/cache/census/block_groups")
TABLE = "bronze.bronze_census_block_group"
BATCH = 2_000

CREATE_SQL = f"""
    CREATE EXTENSION IF NOT EXISTS postgis;
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        geoid        text    NOT NULL CHECK (geoid ~ '^[0-9]{{12}}$'),
        vintage      integer NOT NULL,
        state_code   text,
        county_geoid text    NOT NULL,
        geom         geometry(MultiPolygon, 4326) NOT NULL,
        loaded_at    timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (geoid, vintage)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (geoid, vintage, state_code, county_geoid, geom)
    SELECT v.geoid, v.vintage::int, v.state_code, v.county_geoid,
           ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(v.geojson), 4326)), 3))
    FROM (VALUES %s) AS v(geoid, vintage, state_code, county_geoid, geojson)
    ON CONFLICT (geoid, vintage) DO UPDATE SET
        state_code = EXCLUDED.state_code, county_geoid = EXCLUDED.county_geoid, geom = EXCLUDED.geom, loaded_at = now()
"""


def zip_path(cache_root: Path, vintage: int) -> Path:
    return cache_root / str(vintage) / f"cb_{vintage}_us_bg_500k.zip"


def block_group_rows(path: Path, vintage: int) -> Iterator[tuple[str, int, str | None, str, str]]:
    """(geoid, vintage, state_code, county_geoid, geojson) per polygon. A record with no 12-digit id or no shape is skipped."""
    import shapefile  # pyshp

    with shapefile.Reader(str(path)) as reader:
        for sr in reader.iterShapeRecords():
            rec = sr.record.as_dict()
            geoid = str(rec.get("GEOID") or "").strip()
            if len(geoid) != 12 or not geoid.isdigit() or not sr.shape.points:
                continue
            yield geoid, vintage, state_code_for_geoid(geoid), geoid[:5], json.dumps(sr.shape.__geo_interface__)


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--vintage", type=int, default=2025)
    parser.add_argument("--cache-root", type=Path, default=CACHE_ROOT)
    parser.add_argument("--dry-run", action="store_true", help="Read and count the file, write nothing.")
    parser.add_argument("--dsn", default="", help="Postgres URL (default: the local warehouse). Neon is never read.")
    args = parser.parse_args(argv)

    path = zip_path(args.cache_root, args.vintage)
    if not path.exists():
        logger.error("{} not found; download it from www2.census.gov/geo/tiger/GENZ{}/shp/", path, args.vintage)
        return 2
    rows = block_group_rows(path, args.vintage)
    if args.dry_run:
        logger.success("Dry run: {:,} block groups in the file; nothing written", sum(1 for _ in rows))
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    written = 0
    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        while batch := list(islice(rows, BATCH)):
            execute_values(cur, UPSERT_SQL, batch, page_size=BATCH)
            written += len(batch)
            if written % 50_000 < BATCH:
                logger.info("{:,} block groups written", written)
        cur.execute(f"ANALYZE {TABLE}")
    logger.success("Loaded {:,} Census {} block groups into {}", written, args.vintage, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
