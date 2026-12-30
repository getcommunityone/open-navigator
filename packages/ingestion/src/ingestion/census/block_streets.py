"""Store which streets bound a Census block, how many homes it has, and the main roads of its tract (#5636).

A private home is never shown by its address. A block with 10 or more homes is named by the streets around it, and any other
home by its tract. This job loads what those names are made of. dbt (``int_census__home_area``) writes them.

    python -m ingestion.census.block_streets                    # every county with a home whose tract isn't loaded yet
    python -m ingestion.census.block_streets --counties 01125   # only these counties

Sources: the Census Bureau's 2020 TIGER/Line edges and faces (one pair of files per county, about 20 MB, read in memory and
not kept) and the 2020 count of housing units per block (Census API, needs CENSUS_API_KEY). One request at a time.

An edge is one piece of line with a face on each side, and a face belongs to one block. So a street bounds a block when one
of its edges has that block on one side and another block on the other. A creek or a rail line does too, and it counts in the
length of the outline, but it is never saved as a street.

It only adds rows: a tract already loaded is not loaded again.
"""

from __future__ import annotations

import argparse
import io
import math
import os
import zipfile
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

import httpx
import psycopg2
from loguru import logger
from psycopg2.extras import execute_values

from ingestion.census.zcta_blocks import PL_URL, Polite

TIGER_URL = "https://www2.census.gov/geo/tiger/TIGER2020"
MAIN_ROADS = ("S1100", "S1200")  # primary and secondary roads
METERS_PER_DEGREE = 111_320

BLOCKS = "bronze.bronze_census_block_outline_2020"
STREETS = "bronze.bronze_census_block_street_2020"
ROADS = "bronze.bronze_census_tract_road_2020"
CREATE_SQL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {BLOCKS} (
    block_geoid text PRIMARY KEY, housing_units integer, outline_meters double precision NOT NULL,
    latitude double precision NOT NULL, longitude double precision NOT NULL, loaded_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS {STREETS} (
    block_geoid text NOT NULL, street_name text NOT NULL, road_class text NOT NULL, meters double precision NOT NULL,
    PRIMARY KEY (block_geoid, street_name));
CREATE TABLE IF NOT EXISTS {ROADS} (
    tract_geoid text NOT NULL, road_name text NOT NULL, road_class text NOT NULL, meters double precision NOT NULL,
    PRIMARY KEY (tract_geoid, road_name));
"""
#: The tracts homes are in. Connecticut's planning regions (09110 to 09190) are not in the 2020 files, so its homes keep the
#: tract's number.
TRACTS_SQL = f"""
SELECT DISTINCT t.tract_geoid FROM bronze.place_home_tract t
WHERE t.tract_geoid IS NOT NULL AND t.tract_geoid !~ '^091[1-9]0'
  AND NOT EXISTS (SELECT 1 FROM {BLOCKS} b WHERE b.block_geoid >= t.tract_geoid AND b.block_geoid < t.tract_geoid || ':')
"""


@dataclass
class County:
    """What one county's files say about the wanted tracts."""

    outline: Counter[str] = field(default_factory=Counter)  # block -> metres around it
    point: dict[str, tuple[float, float]] = field(default_factory=dict)  # block -> a point inside it
    streets: dict[tuple[str, str], Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    roads: dict[tuple[str, str], Counter[str]] = field(default_factory=lambda: defaultdict(Counter))


def read_layer(data: bytes):
    """A zipped TIGER/Line shapefile, opened from memory."""
    import shapefile  # pyshp

    z = zipfile.ZipFile(io.BytesIO(data))
    parts = {n.rsplit(".", 1)[-1]: n for n in z.namelist() if n.endswith((".dbf", ".shp", ".shx"))}
    return shapefile.Reader(**{ext: io.BytesIO(z.read(name)) for ext, name in parts.items()})


def meters(points: Sequence[Sequence[float]]) -> float:
    east = math.cos(math.radians(points[0][1]))
    return METERS_PER_DEGREE * sum(
        math.hypot((b[0] - a[0]) * east, b[1] - a[1]) for a, b in pairwise(points)
    )


def read_county(edges: bytes, faces: bytes, tracts: set[str]) -> County:
    found = County()
    block_of: dict[int, str] = {}
    largest: dict[str, int] = {}
    fields = ["TFID", "STATEFP20", "COUNTYFP20", "TRACTCE20", "BLOCKCE20", "ATOTAL", "INTPTLAT", "INTPTLON"]
    for record in read_layer(faces).iterRecords(fields=fields):
        r = record.as_dict()
        block = f"{r['STATEFP20']}{r['COUNTYFP20']}{r['TRACTCE20']}{r['BLOCKCE20']}"
        block_of[r["TFID"]] = block
        if block[:11] in tracts and int(r["ATOTAL"] or 0) >= largest.get(block, -1):
            largest[block] = int(r["ATOTAL"] or 0)
            found.point[block] = (float(r["INTPTLAT"]), float(r["INTPTLON"]))

    layer = read_layer(edges)
    for i, record in enumerate(layer.iterRecords(fields=["TFIDL", "TFIDR", "FULLNAME", "MTFCC", "ROADFLG"])):
        r = record.as_dict()
        sides = {block_of.get(r["TFIDL"], ""), block_of.get(r["TFIDR"], "")}
        name = " ".join((r["FULLNAME"] or "").split()) if r["ROADFLG"] == "Y" else ""
        bounds = [b for b in sides if b[:11] in tracts] if len(sides) == 2 else []
        beside = {b[:11] for b in sides} & tracts if name and r["MTFCC"] in MAIN_ROADS else set()
        if not bounds and not beside:
            continue
        long = meters(layer.shape(i).points)
        for block in bounds:
            found.outline[block] += long
            if name:
                found.streets[block, name][r["MTFCC"]] += long
        for tract in beside:
            found.roads[tract, name][r["MTFCC"]] += long
    return found


def parse_housing(rows: list[list[str]]) -> dict[str, int]:
    """block -> housing units, from the Census API's [header, rows...] answer."""
    at = {k: rows[0].index(k) for k in ("H1_001N", "state", "county", "tract", "block")}
    return {
        "".join(r[at[k]] for k in ("state", "county", "tract", "block")): int(r[at["H1_001N"]]) for r in rows[1:]
    }


def fetch_county(http: Polite, county: str) -> tuple[bytes, bytes, dict[str, int]]:
    edges = http.get(f"{TIGER_URL}/EDGES/tl_2020_{county}_edges.zip").content
    faces = http.get(f"{TIGER_URL}/FACES/tl_2020_{county}_faces.zip").content
    where = {"for": "block:*", "in": f"state:{county[:2]} county:{county[2:]}"}
    housing = http.get(PL_URL, get="H1_001N", key=os.environ["CENSUS_API_KEY"], **where).json()
    return edges, faces, parse_housing(housing)


def _longest(classes: Counter[str]) -> str:
    return classes.most_common(1)[0][0]


def save(cur, found: County, housing: dict[str, int]) -> int:
    blocks = [(b, housing.get(b), found.outline[b], *found.point[b]) for b in sorted(found.point) if found.outline[b] > 0]
    streets = [(b, name, _longest(c), sum(c.values())) for (b, name), c in found.streets.items()]
    roads = [(t, name, _longest(c), sum(c.values())) for (t, name), c in found.roads.items()]
    for table, columns, rows in (
        (STREETS, "block_geoid, street_name, road_class, meters", streets),
        (ROADS, "tract_geoid, road_name, road_class, meters", roads),
        (BLOCKS, "block_geoid, housing_units, outline_meters, latitude, longitude", blocks),
    ):
        if rows:
            execute_values(cur, f"INSERT INTO {table} ({columns}) VALUES %s ON CONFLICT DO NOTHING", rows, page_size=2000)
    return len(blocks)


def run(
    database_url: str,
    counties: Iterable[str] = (),
    fetch: Callable[[str], tuple[bytes, bytes, dict[str, int]]] | None = None,
) -> dict[str, int]:
    counts = {"counties": 0, "blocks": 0, "missing": 0}
    conn = psycopg2.connect(database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            cur.execute("SELECT to_regclass('bronze.place_home_tract')")
            if cur.fetchone()[0] is None:
                logger.warning("No home has been looked up yet, so there is no block to load")
                return counts
            cur.execute(TRACTS_SQL)
            wanted: dict[str, set[str]] = defaultdict(set)
            for (tract,) in cur.fetchall():
                wanted[tract[:5]].add(tract)
        if only := set(counties):
            wanted = {c: t for c, t in wanted.items() if c in only}
        if not wanted:
            logger.success("Every home's tract is loaded")
            return counts
        if fetch is None:
            if not os.environ.get("CENSUS_API_KEY"):
                raise SystemExit("Set CENSUS_API_KEY (the count of homes in a block comes from the Census API)")
            http = Polite()

            def fetch(county: str) -> tuple[bytes, bytes, dict[str, int]]:
                return fetch_county(http, county)

        # the counties with the most homes' tracts first, so a job that stops early has done the most
        for county, tracts in sorted(wanted.items(), key=lambda x: (-len(x[1]), x[0])):
            try:
                edges, faces, housing = fetch(county)
            except httpx.HTTPStatusError as err:  # no such county in 2020: its homes keep the tract's number
                logger.warning("County {}: {}", county, err.response.status_code)
                counts["missing"] += 1
                continue
            found = read_county(edges, faces, tracts)
            with conn, conn.cursor() as cur:  # each county is saved, so a later failure costs one county
                counts["blocks"] += save(cur, found, housing)
            counts["counties"] += 1
            if counts["counties"] % 20 == 0:
                logger.info("{:,} of {:,} counties, {:,} blocks", counts["counties"], len(wanted), counts["blocks"])
    finally:
        conn.close()
    logger.success("Block streets: {}", counts)
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--database-url", default="")
    ap.add_argument("--counties", nargs="*", default=[], help="5-digit county codes (default: every county with a home)")
    args = ap.parse_args(argv)
    run(args.database_url or os.environ.get("DATABASE_URL") or os.environ["NEON_DATABASE_URL_DEV"], args.counties)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
