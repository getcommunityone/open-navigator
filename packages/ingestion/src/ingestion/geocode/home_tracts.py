"""Store each private home's census block group and tract, and nothing else about where it is (#5560).

Reads the homes from ``staging.stg_places__home_address`` and, for rows already blanked, from the copy dbt kept in
``bronze.place_home_address``. Asks the Census batch geocoder (free) for a point, and keeps only the block group that
contains it and its tract (the first 11 digits). Neither the address nor the point is written or logged. No match means
neither. It only adds rows; the addresses themselves are blanked by dbt (``macros/mask_home_places.sql``).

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
    MAX_BATCH,
    CensusAddress,
    CensusBatchGeocoder,
    CensusGeocodeResult,
)

CREATE_SQL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.place_home_tract (
    event_place_id text PRIMARY KEY,
    tract_geoid    text,
    looked_up_at   timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE bronze.place_home_tract ADD COLUMN IF NOT EXISTS block_group_geoid text
"""

HOMES_VIEW = "staging.stg_places__home_address"
COPY_TABLE = "bronze.place_home_address"
VIEW_HOMES_SQL = f"SELECT event_place_id, address, city, state_code FROM {HOMES_VIEW} WHERE is_home"
# A row blanked before its lookup is in the copy only. The copy is made by dbt, so it may not exist yet.
COPY_HOMES_SQL = f"""
SELECT event_place_id, coalesce(nullif(btrim(street_address), ''), normalized_address, raw_text), city, state_code
FROM {COPY_TABLE}
"""
NEW_HOMES_SQL = """
SELECT DISTINCT ON (h.event_place_id) h.event_place_id, coalesce(h.address, ''), coalesce(h.city, ''), coalesce(h.state_code, '')
FROM ({homes}) AS h(event_place_id, address, city, state_code)
WHERE NOT EXISTS (
    SELECT 1 FROM bronze.place_home_tract t WHERE t.event_place_id = h.event_place_id
      AND (t.tract_geoid IS NULL OR t.block_group_geoid IS NOT NULL))
ORDER BY h.event_place_id
"""

TRACTS_SQL = """
SELECT v.key, t.geoid
FROM (VALUES %s) AS v(key, lat, lon)
CROSS JOIN LATERAL (
    SELECT b.geoid FROM bronze.bronze_census_block_group b
    WHERE ST_Contains(b.geom, ST_SetSRID(ST_MakePoint(v.lon, v.lat), 4326))
    ORDER BY b.vintage DESC LIMIT 1
) AS t
"""

Geocode = Callable[[list[CensusAddress]], list[CensusGeocodeResult]]


def lookup_block_groups(cur: Any, points: dict[str, tuple[float, float]]) -> dict[str, str]:
    if not points:
        return {}
    rows = [(k, lat, lon) for k, (lat, lon) in points.items()]
    return dict(execute_values(cur, TRACTS_SQL, rows, page_size=1000, fetch=True))


def run(database_url: str, geocode: Geocode | None = None, block_groups: Callable = lookup_block_groups) -> dict[str, int]:
    geocode = geocode or CensusBatchGeocoder().geocode_batch
    counts = {"homes": 0, "with_tract": 0}
    conn = psycopg2.connect(database_url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            cur.execute("SELECT to_regclass(%s) IS NOT NULL, to_regclass(%s) IS NOT NULL", [HOMES_VIEW, COPY_TABLE])
            has_view, has_copy = cur.fetchone()
            if not has_view:  # the nightly job goes on without it
                logger.warning("{} is not built yet, so only homes already blanked are looked up", HOMES_VIEW)
            sources = [q for q, there in ((VIEW_HOMES_SQL, has_view), (COPY_HOMES_SQL, has_copy)) if there]
            if not sources:
                return counts
            cur.execute(NEW_HOMES_SQL.format(homes=" UNION ALL ".join(sources)))
            homes: dict[tuple[str, str, str], list[str]] = {}
            for event_place_id, street, city, state in cur.fetchall():
                homes.setdefault((street.strip(), city.strip(), state.strip()), []).append(event_place_id)
        addresses = list(homes)
        for start in range(0, len(addresses), MAX_BATCH):
            chunk = addresses[start : start + MAX_BATCH]
            found = geocode([CensusAddress(str(i), *address) for i, address in enumerate(chunk)])
            points = {r.record_id: (r.latitude, r.longitude) for r in found if r.matched}
            with conn, conn.cursor() as cur:  # each batch is saved, so a later failure costs one batch
                found_in = block_groups(cur, points)
                rows = [(pid, (found_in.get(str(i)) or "")[:11] or None, found_in.get(str(i)))
                        for i, address in enumerate(chunk) for pid in homes[address]]  # fmt: skip
                execute_values(cur, "INSERT INTO bronze.place_home_tract (event_place_id, tract_geoid, block_group_geoid) "
                               "VALUES %s ON CONFLICT (event_place_id) DO UPDATE SET tract_geoid = EXCLUDED.tract_geoid, "
                               "block_group_geoid = EXCLUDED.block_group_geoid, looked_up_at = now()",
                               rows, page_size=1000)  # fmt: skip
            counts["homes"] += len(rows)
            counts["with_tract"] += sum(1 for _, tract, _group in rows if tract)
            logger.info("Census batch done: {:,} homes so far, {:,} with a tract", counts["homes"], counts["with_tract"])
    finally:
        conn.close()
    logger.success("Home tracts: {}", counts)
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--database-url", default="")
    args = ap.parse_args(argv)
    run(args.database_url or os.environ.get("DATABASE_URL") or os.environ["NEON_DATABASE_URL_DEV"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
