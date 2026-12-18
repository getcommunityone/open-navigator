"""Land Census cartographic boundary polygons in bronze, for PostGIS joins (#2229).

Layers: state, county, place, cousub, and the state senate (sldu), state house (sldl) and congressional (cd) districts
(#4404).

    python -m ingestion.census.boundaries                      # 2025, every layer, from data/cache
    python -m ingestion.census.boundaries --layer sldu --layer sldl --layer cd   # the districts
    python -m ingestion.census.boundaries --layer county       # one layer
    python -m ingestion.census.boundaries --vintage 2023 --dry-run

Source: U.S. Census Bureau cartographic boundary files, 1:500k (``cb_<year>_us_<layer>_500k``), public domain.
They are read from ``data/cache/census/shapefiles/<year>/`` (``scrapers.census.download_census_shapefiles``
downloads them; ``--types cousubs`` for county subdivisions, ``--types sldu sldl cd`` for the districts). Each polygon lands as PostGIS geometry with its GEOID, name and state, upserted on
(layer, vintage, geoid), so a re-run of the same files changes nothing. dbt does the spatial joins (for example
``alpr_camera``, which places each license plate reader camera in its county and city).

The files are NAD83 (EPSG:4269). They are stored as SRID 4326: the two datums differ by about a metre in the
contiguous US, far below what a county or city boundary join can tell apart.

Needs PostGIS on the server; the loader runs ``CREATE EXTENSION IF NOT EXISTS postgis``.
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Iterator
from pathlib import Path

from loguru import logger

CACHE_ROOT = Path("data/cache/census/shapefiles")
TABLE = "bronze.bronze_census_boundary"
# cousub: towns and townships (#2753). sldu/sldl: state senate and house districts; cd: congressional districts (#4404).
LAYERS = ("state", "county", "place", "cousub", "sldu", "sldl", "cd")
# The congressional file is named for the Congress it serves: cd119 from the 2024 files on (#4404).
FILE_LAYER = {"cd": "cd119"}


def shapefile_path(cache_root: Path, vintage: int, layer: str) -> Path:
    """The shapefile's path without its extension (pyshp finds .shp/.dbf/.shx)."""
    stem = f"cb_{vintage}_us_{FILE_LAYER.get(layer, layer)}_500k"
    return cache_root / str(vintage) / stem / stem


def boundary_rows(path: Path, layer: str, vintage: int) -> Iterator[tuple]:
    """(layer, vintage, geoid, name, name_lsad, state_fips, state_code, aland, awater, geojson) per polygon."""
    import shapefile  # pyshp

    with shapefile.Reader(str(path)) as reader:
        for sr in reader.iterShapeRecords():
            rec = sr.record.as_dict()
            geoid = (rec.get("GEOID") or "").strip()
            if not geoid or not sr.shape.points:
                continue
            yield (
                layer,
                vintage,
                geoid,
                # The congressional file has no NAME, only NAMELSAD ("Congressional District 7").
                (rec.get("NAME") or rec.get("NAMELSAD") or "").strip() or None,
                (rec.get("NAMELSAD") or rec.get("NAME") or "").strip() or None,
                (rec.get("STATEFP") or "").strip() or None,
                (rec.get("STUSPS") or "").strip() or None,
                rec.get("ALAND"),
                rec.get("AWATER"),
                json.dumps(sr.shape.__geo_interface__),
            )


CREATE_SQL = f"""
    CREATE EXTENSION IF NOT EXISTS postgis;
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        layer       text    NOT NULL,
        vintage     integer NOT NULL,
        geoid       text    NOT NULL,
        name        text,
        name_lsad   text,
        state_fips  text,
        state_code  text,
        aland       bigint,
        awater      bigint,
        geom        geometry(MultiPolygon, 4326) NOT NULL,
        loaded_at   timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (layer, vintage, geoid)
    );
    CREATE INDEX IF NOT EXISTS ix_bronze_census_boundary_geom ON {TABLE} USING gist (geom);
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (layer, vintage, geoid, name, name_lsad, state_fips, state_code, aland, awater, geom)
    SELECT v.layer, v.vintage::int, v.geoid, v.name, v.name_lsad, v.state_fips, v.state_code, v.aland::bigint,
           v.awater::bigint,
           ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(v.geojson), 4326)), 3))
    FROM (VALUES %s) AS v(layer, vintage, geoid, name, name_lsad, state_fips, state_code, aland, awater, geojson)
    ON CONFLICT (layer, vintage, geoid) DO UPDATE SET
        name = EXCLUDED.name, name_lsad = EXCLUDED.name_lsad, state_fips = EXCLUDED.state_fips,
        state_code = EXCLUDED.state_code, aland = EXCLUDED.aland, awater = EXCLUDED.awater,
        geom = EXCLUDED.geom, loaded_at = now()
"""


def _dsn(explicit: str | None = None) -> str:
    """``--dsn``, else a Postgres ``OPEN_NAVIGATOR_DATABASE_URL``/``DATABASE_URL``. Neon variables are never read (#441)."""
    if explicit and explicit.strip():
        return explicit.strip()
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "DATABASE_URL"):
        url = (os.environ.get(var) or "").strip()
        if url.startswith(("postgresql://", "postgres://")):
            return url
    raise RuntimeError(
        "No local database URL configured: pass --dsn or set OPEN_NAVIGATOR_DATABASE_URL. Neon is never read."
    )


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--vintage", type=int, default=2025)
    parser.add_argument("--layer", choices=LAYERS, action="append", help="Repeatable; default every layer.")
    parser.add_argument("--cache-root", type=Path, default=CACHE_ROOT)
    parser.add_argument("--dry-run", action="store_true", help="Read the files, write nothing.")
    parser.add_argument("--dsn", default="", help="Postgres URL (default: the local warehouse). Neon is never read.")
    args = parser.parse_args(argv)

    layers = args.layer or list(LAYERS)
    parsed: dict[str, list[tuple]] = {}
    for layer in layers:
        path = shapefile_path(args.cache_root, args.vintage, layer)
        if not path.with_suffix(".shp").exists():
            logger.error(
                "{} not found; download it with scrapers.census.download_census_shapefiles", path.with_suffix(".shp")
            )
            return 2
        parsed[layer] = list(boundary_rows(path, layer, args.vintage))
        logger.info("{} {}: {:,} polygons", args.vintage, layer, len(parsed[layer]))

    if args.dry_run:
        logger.success("Dry run: files read; nothing written")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        for layer, rows in parsed.items():
            execute_values(cur, UPSERT_SQL, rows, page_size=200)
            logger.info("{}: {:,} {} polygons written", TABLE, len(rows), layer)
        conn.commit()
    logger.success("Loaded Census {} boundaries ({}) into {}", args.vintage, ", ".join(layers), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
