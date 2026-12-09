"""Geocode help resources that have a street address but no coordinates (#2678).

Reads ``public.homeless_resource`` (shelters, food banks, health centers, benefit offices) for rows with a street
address, a city and a state, no latitude or longitude, and a location that is not withheld. Geocodes them with the free
US Census batch geocoder and writes one row per resource to ``bronze.bronze_homeless_resource_geocode``. The
``homeless_resource`` mart uses that point only when the source gave none.

- A no-match is recorded (``match_status = 'no_match'``) so the next run skips it; ``--retry-misses`` tries them again.
- A transport error (timeout, 5xx) is not recorded, so the next run retries those rows.
- Withheld locations (domestic violence shelters), and addresses that say the location is private ("Not disclosed",
  "Confidential"), are never sent to the geocoder.

Run::

    python -m ingestion.geocode.backfill_homeless_resources --dry-run
    python -m ingestion.geocode.backfill_homeless_resources
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import psycopg2
import psycopg2.extras
from core_lib.db import dsn_host, resolve_target_database_url
from loguru import logger

from .census_batch import (
    MAX_BATCH,
    CensusAddress,
    CensusBatchGeocoder,
    CensusGeocodeResult,
)

GEOCODE_SOURCE = "census_batch"

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS bronze.bronze_homeless_resource_geocode (
    resource_id     text PRIMARY KEY,
    query_text      text,
    latitude        double precision,
    longitude       double precision,
    match_status    text NOT NULL,
    matched_address text,
    geocode_source  text NOT NULL,
    geocoded_at     timestamptz NOT NULL DEFAULT now()
)
"""

TARGETS_SQL = """
SELECT r.resource_id, r.address, r.city, r.state_code, r.zip
FROM public.homeless_resource r
WHERE r.latitude IS NULL
  AND NOT coalesce(r.location_withheld, false)
  AND nullif(trim(r.address), '') IS NOT NULL
  -- not an address: a private location ("Not disclosed", "Confidential") or instructions ("Appointment by Phone")
  AND r.address !~* '(not disclosed|undisclosed|confidential|withheld|by appointment|appointment by|call for)'
  AND nullif(trim(r.city), '') IS NOT NULL
  AND r.state_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM bronze.bronze_homeless_resource_geocode g
      WHERE g.resource_id = r.resource_id
        AND (g.match_status = 'match' OR NOT %(retry_misses)s)
  )
ORDER BY r.resource_id
"""

UPSERT_SQL = """
INSERT INTO bronze.bronze_homeless_resource_geocode
    (resource_id, query_text, latitude, longitude, match_status, matched_address, geocode_source, geocoded_at)
VALUES %s
ON CONFLICT (resource_id) DO UPDATE SET
    query_text = EXCLUDED.query_text,
    latitude = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude,
    match_status = EXCLUDED.match_status,
    matched_address = EXCLUDED.matched_address,
    geocode_source = EXCLUDED.geocode_source,
    geocoded_at = EXCLUDED.geocoded_at
"""


@dataclass(frozen=True)
class Target:
    resource_id: str
    address: str
    city: str
    state_code: str
    zip_code: str

    @property
    def query_text(self) -> str:
        return ", ".join(
            p
            for p in (
                self.address,
                self.city,
                f"{self.state_code} {self.zip_code}".strip(),
            )
            if p
        )

    def to_census(self) -> CensusAddress:
        return CensusAddress(
            record_id=self.resource_id,
            street=self.address.strip()[:100],
            city=self.city.strip()[:50],
            state=self.state_code.strip()[:2],
            zip_code=(self.zip_code or "").strip()[:5],
        )


def rows_to_targets(rows: list[tuple]) -> list[Target]:
    return [
        Target(
            str(rid),
            (addr or "").strip(),
            (city or "").strip(),
            (st or "").strip(),
            (zip_ or "").strip(),
        )
        for rid, addr, city, st, zip_ in rows
    ]


def result_rows(
    targets: list[Target], results: list[CensusGeocodeResult]
) -> list[tuple]:
    """One bronze row per target the geocoder answered: a match with its point, else a no-match."""
    by_id = {t.resource_id: t for t in targets}
    out: list[tuple] = []
    for res in results:
        t = by_id.get(res.record_id)
        if t is None:
            continue
        matched = res.matched and res.latitude is not None and res.longitude is not None
        out.append(
            (
                t.resource_id,
                t.query_text,
                res.latitude if matched else None,
                res.longitude if matched else None,
                "match" if matched else "no_match",
                res.matched_address if matched else None,
                GEOCODE_SOURCE,
            )
        )
    return out


def run(
    *, dry_run: bool, limit: int | None, retry_misses: bool, batch_size: int
) -> tuple[int, int]:
    dsn = resolve_target_database_url("dev")
    logger.info("Target database: {}", dsn_host(dsn))
    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            cur.execute(TARGETS_SQL, {"retry_misses": retry_misses})
            targets = rows_to_targets(cur.fetchall())
        if limit:
            targets = targets[:limit]
        logger.info("{:,} resources to geocode", len(targets))
        if dry_run or not targets:
            for t in targets[:10]:
                logger.info("  {} | {}", t.resource_id, t.query_text)
            return 0, len(targets)
        geocoder = CensusBatchGeocoder()
        matched = 0
        for start in range(0, len(targets), batch_size):
            chunk = targets[start : start + batch_size]
            try:
                results = geocoder.geocode_batch([t.to_census() for t in chunk])
            except OSError as exc:  # transport error (URLError, timeout): leave unrecorded so the next run retries
                logger.warning(
                    "Census batch {}-{} failed, not recorded: {}",
                    start,
                    start + len(chunk),
                    exc,
                )
                continue
            rows = result_rows(chunk, results)
            with conn, conn.cursor() as cur:
                psycopg2.extras.execute_values(
                    cur,
                    UPSERT_SQL,
                    rows,
                    template="(%s, %s, %s, %s, %s, %s, %s, now())",
                )
            n = sum(1 for r in rows if r[4] == "match")
            matched += n
            logger.info(
                "Batch {}-{}: {} matched of {}",
                start,
                start + len(chunk),
                n,
                len(chunk),
            )
        logger.success("Geocoded {:,} of {:,} resources", matched, len(targets))
        return matched, len(targets)
    finally:
        conn.close()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Geocode help resources with an address but no coordinates (#2678)"
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="List what would be geocoded; send nothing",
    )
    p.add_argument("--limit", type=int, default=None, help="Geocode at most this many")
    p.add_argument(
        "--retry-misses",
        action="store_true",
        help="Also retry addresses the geocoder didn't match before",
    )
    p.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help=f"Addresses per Census request (max {MAX_BATCH})",
    )
    return p


def main() -> None:
    args = build_parser().parse_args()
    run(
        dry_run=args.dry_run,
        limit=args.limit,
        retry_misses=args.retry_misses,
        batch_size=min(args.batch_size, MAX_BATCH),
    )


if __name__ == "__main__":
    main()
