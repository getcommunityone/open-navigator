"""Store each private home's census block, block group and tract, and nothing else about where it is (#5560, #5636).

Reads the homes from ``staging.stg_places__home_address``, asks the Census batch geocoder (free) for a point and its 2020
block, and keeps only the block, the block group that contains the point and its tract (the first 11 digits). Neither the
address nor the point is written or logged. No match means none of them. It only adds: a home already looked up keeps its
tract and block group. An address the service gave no answer for is not saved, so the next run asks again.

Homes looked up before blocks were kept (#5636) are asked about once more, for the block alone (``block_asked_at``).
``event_place_home`` reads the answer, and the public views show the area in place of the address.

    python -m ingestion.geocode.home_tracts
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Callable, Sequence
from typing import Any

import psycopg2
from loguru import logger
from psycopg2.extras import execute_values

from ingestion.geocode.census_batch import (
    VINTAGE_2020,
    CensusAddress,
    CensusBatchGeocoder,
    CensusGeocodeResult,
)

BATCH = 1000  # with blocks the service takes about 30 seconds for 1,000 addresses, so a batch stays well inside its time limit

CREATE_SQL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.place_home_tract (
    event_place_id text PRIMARY KEY,
    tract_geoid    text,
    looked_up_at   timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE bronze.place_home_tract ADD COLUMN IF NOT EXISTS block_group_geoid text;
ALTER TABLE bronze.place_home_tract ADD COLUMN IF NOT EXISTS block_geoid text;
ALTER TABLE bronze.place_home_tract ADD COLUMN IF NOT EXISTS block_asked_at timestamptz
"""

HOMES_VIEW = "staging.stg_places__home_address"
NEW_HOMES_SQL = f"""
SELECT h.event_place_id, coalesce(h.address, ''), coalesce(h.city, ''), coalesce(h.state_code, '')
FROM {HOMES_VIEW} h
WHERE h.is_home AND NOT EXISTS (SELECT 1 FROM bronze.place_home_tract t WHERE t.event_place_id = h.event_place_id)
ORDER BY h.event_place_id
"""

#: Homes with a tract from before blocks were kept.
NO_BLOCK_YET_SQL = f"""
SELECT h.event_place_id, coalesce(h.address, ''), coalesce(h.city, ''), coalesce(h.state_code, '')
FROM {HOMES_VIEW} h
JOIN bronze.place_home_tract t ON t.event_place_id = h.event_place_id
WHERE h.is_home AND t.tract_geoid IS NOT NULL AND t.block_asked_at IS NULL
ORDER BY h.event_place_id
"""

SHAPES = "bronze.bronze_census_block_group"
TRACTS_SQL = f"""
SELECT v.key, t.geoid
FROM (VALUES %s) AS v(key, lat, lon)
CROSS JOIN LATERAL (
    SELECT b.geoid FROM {SHAPES} b
    WHERE ST_Contains(b.geom, ST_SetSRID(ST_MakePoint(v.lon, v.lat), 4326))
    ORDER BY b.vintage DESC LIMIT 1
) AS t
"""

Geocode = Callable[[list[CensusAddress]], list[CensusGeocodeResult]]


def lookup_block_groups(
    cur: Any, points: dict[str, tuple[float, float]]
) -> dict[str, str]:
    if not points:
        return {}
    rows = [(k, lat, lon) for k, (lat, lon) in points.items()]
    return dict(execute_values(cur, TRACTS_SQL, rows, page_size=1000, fetch=True))


def _by_address(rows: list[tuple[str, str, str, str]]) -> dict[tuple[str, str, str], list[str]]:
    homes: dict[tuple[str, str, str], list[str]] = {}
    for event_place_id, *address in rows:
        street, city, state = (part.strip() for part in address)
        homes.setdefault((street, city, state), []).append(event_place_id)
    return homes


def _batches(homes: dict[tuple[str, str, str], list[str]], geocode: Geocode):
    """Each batch's addresses and the service's answers. Stops when it answers for less than half of a batch."""
    addresses = list(homes)
    for start in range(0, len(addresses), BATCH):
        chunk = addresses[start : start + BATCH]
        found = geocode([CensusAddress(str(i), *address) for i, address in enumerate(chunk)])
        if len({r.record_id for r in found}) * 2 < len(chunk):
            logger.error(
                "The Census service answered for {:,} of {:,} addresses; nothing from this batch is saved, and the next run asks again",
                len(found),
                len(chunk),
            )
            return
        yield chunk, found


def run(
    database_url: str,
    geocode: Geocode | None = None,
    block_groups: Callable = lookup_block_groups,
) -> dict[str, int]:
    geocode = geocode or CensusBatchGeocoder(include_geographies=True, vintage=VINTAGE_2020).geocode_batch
    counts = {"homes": 0, "with_tract": 0, "with_block": 0}
    conn = psycopg2.connect(database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            for needed in (HOMES_VIEW, SHAPES):
                cur.execute("SELECT to_regclass(%s)", [needed])
                if cur.fetchone()[0] is None:  # the nightly job goes on without it
                    logger.warning("{} is not built yet, so no home is looked up", needed)
                    return counts
            cur.execute(NEW_HOMES_SQL)
            new = _by_address(cur.fetchall())
            cur.execute(NO_BLOCK_YET_SQL)
            no_block = _by_address(cur.fetchall())
        # each batch is saved, so a later failure costs one batch
        for chunk, found in _batches(new, geocode):
            answered = {r.record_id: r for r in found}
            points = {r.record_id: (r.latitude, r.longitude) for r in found if r.matched}
            with conn, conn.cursor() as cur:
                found_in = block_groups(cur, points)
                rows = [
                    (pid, (found_in.get(str(i)) or "")[:11] or None, found_in.get(str(i)), answered[str(i)].block_geoid)
                    for i, address in enumerate(chunk) if str(i) in answered for pid in new[address]
                ]  # fmt: skip
                execute_values(cur, "INSERT INTO bronze.place_home_tract (event_place_id, tract_geoid, block_group_geoid, block_geoid, "
                               "block_asked_at) VALUES %s ON CONFLICT (event_place_id) DO NOTHING", rows,
                               template="(%s, %s, %s, %s, now())", page_size=1000)  # fmt: skip
            counts["homes"] += len(rows)
            counts["with_tract"] += sum(1 for r in rows if r[1])
            counts["with_block"] += sum(1 for r in rows if r[3])
            logger.info("New homes so far: {}", counts)
        for chunk, found in _batches(no_block, geocode):
            rows = [(pid, r.block_geoid) for r in found for pid in no_block[chunk[int(r.record_id)]]]
            with conn, conn.cursor() as cur:
                execute_values(cur, "UPDATE bronze.place_home_tract t SET block_geoid = v.block, block_asked_at = now() "
                               "FROM (VALUES %s) AS v(id, block) WHERE t.event_place_id = v.id AND t.block_asked_at IS NULL",
                               rows, template="(%s, %s::text)", page_size=1000)  # fmt: skip
            counts["with_block"] += sum(1 for r in rows if r[1])
            logger.info("Homes that now have a block: {:,}", counts["with_block"])
    finally:
        conn.close()
    logger.success("Home tracts: {}", counts)
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--database-url", default="")
    args = ap.parse_args(argv)
    run(
        args.database_url
        or os.environ.get("DATABASE_URL")
        or os.environ["NEON_DATABASE_URL_DEV"]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
