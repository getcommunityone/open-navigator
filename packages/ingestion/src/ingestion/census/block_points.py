"""Load the inside point of each Census 2020 block into bronze, so people can be placed inside a boundary.

    python -m ingestion.census.block_points --states CO TX WA            # skips states already loaded
    python -m ingestion.census.block_points --states CO --refresh        # reads a loaded state again

Why (#2928): special district boundaries follow no Census line, so a district's share of a ZIP's people is the
population of the blocks whose inside point falls in the district. `bronze_census_block_2020` (zcta_blocks) has no
location. The points come from the geographic header of the 2020 redistricting files (P.L. 94-171), one zip per state
on www2.census.gov, public domain. Only states with loaded district boundaries are needed.

2020 blocks are fixed, so a load only adds or updates rows; it never removes any.
"""

from __future__ import annotations

import argparse
import csv
import io
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine
from .zcta_blocks import CACHE, Polite

PL_DIR = "https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171"
TABLE = "bronze.bronze_census_block_point_2020"
# The states whose district boundaries ingestion.special_districts.boundaries loads: code -> folder on the Census site.
STATES = {"CO": "Colorado", "TX": "Texas", "WA": "Washington"}
COLS = "block_geoid, state_code, latitude, longitude, source_url"

DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        block_geoid TEXT PRIMARY KEY,
        state_code TEXT NOT NULL,
        latitude DOUBLE PRECISION NOT NULL,
        longitude DOUBLE PRECISION NOT NULL,
        source_url TEXT NOT NULL,
        ingested_at TIMESTAMP DEFAULT NOW()
    )""",
]

# Columns of the pipe-delimited geographic header (2020 P.L. 94-171 technical documentation, 97 fields).
_SUMLEV, _GEOCODE, _LAT, _LON, _FIELDS = 2, 9, 92, 93, 97
_BLOCK = "750"


def source_url(state: str) -> str:
    return f"{PL_DIR}/{STATES[state]}/{state.lower()}2020.pl.zip"


def parse_geo_header(lines: Iterable[str]) -> Iterator[tuple[str, float, float]]:
    """(block_geoid, latitude, longitude) for each block row; other summary levels are skipped."""
    for line in lines:
        f = line.rstrip("\r\n").split("|")
        if len(f) <= _SUMLEV or f[_SUMLEV] != _BLOCK:
            continue
        if len(f) != _FIELDS or len(f[_GEOCODE]) != 15:
            raise ValueError(f"unexpected geographic header layout: {len(f)} fields, block code {f[_GEOCODE]!r}")
        yield f[_GEOCODE], float(f[_LAT]), float(f[_LON])


def read_state(path: Path, state: str) -> list[tuple[str, float, float]]:
    with zipfile.ZipFile(path) as z, z.open(f"{state.lower()}geo2020.pl") as raw:
        return list(parse_geo_header(io.TextIOWrapper(raw, encoding="latin-1")))


def load_state(engine, state: str, points: list[tuple[str, float, float]]) -> None:
    """Add or update one state's points in a single transaction."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    url = source_url(state)
    for block, lat, lon in points:
        w.writerow([block, state, lat, lon, url])
    buf.seek(0)
    raw = engine.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.execute(f"CREATE TEMP TABLE block_point_in (LIKE {TABLE} INCLUDING DEFAULTS) ON COMMIT DROP")
            cur.copy_expert(f"COPY block_point_in ({COLS}) FROM STDIN WITH (FORMAT text)", buf)
            cur.execute(
                f"""INSERT INTO {TABLE} ({COLS}) SELECT {COLS} FROM block_point_in
                    ON CONFLICT (block_geoid) DO UPDATE SET state_code = EXCLUDED.state_code,
                        latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
                        source_url = EXCLUDED.source_url, ingested_at = NOW()"""
            )
        raw.commit()
    finally:
        raw.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load Census 2020 block inside points")
    p.add_argument("--states", nargs="*", type=str.upper, choices=sorted(STATES), default=sorted(STATES))
    p.add_argument("--refresh", action="store_true", help="Read states already loaded again")
    p.add_argument("--dry-run", action="store_true", help="Download and parse, write nothing")
    a = p.parse_args(argv)

    engine = None if a.dry_run else get_engine()
    loaded: set[str] = set()
    if engine is not None:
        with engine.begin() as cx:
            for stmt in DDL:
                cx.execute(text(stmt))
            loaded = {r[0] for r in cx.execute(text(f"SELECT DISTINCT state_code FROM {TABLE}"))}
    http = Polite()
    for state in a.states:
        if state in loaded and not a.refresh:
            logger.info("{} already loaded; skipping", state)
            continue
        points = read_state(http.download(source_url(state), CACHE / "pl" / f"{state.lower()}2020.pl.zip"), state)
        if not points:
            raise RuntimeError(f"no blocks in {source_url(state)}")
        if engine is not None:
            load_state(engine, state, points)
        logger.success("{} {:,} block points for {}", "Read" if engine is None else "Loaded", len(points), state)
    if engine is not None:
        with engine.begin() as cx:
            cx.execute(text(f"ANALYZE {TABLE}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
