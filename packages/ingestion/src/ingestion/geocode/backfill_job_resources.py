"""Geocode American Job Centers (#2709): Census batch first, then OpenStreetMap Nominatim for Census misses.

Reads ``bronze.bronze_job_resource_raw`` and writes one row per center to ``bronze.bronze_job_resource_geocode``
(``resource_id`` = ``ajc:<ID>``). The file's own vendor latitude and longitude (geocodio) are never used.

- Pass 1 (``census_batch``): every center with no row yet goes to the free US Census batch geocoder. A no-match is
  recorded so it isn't asked again.
- Pass 2 (``nominatim``): only Census no-matches not yet asked of Nominatim, one request at a time, at most one per
  second, as ``open-navigator`` (usage policy: https://operations.osmfoundation.org/policies/nominatim/). Every answer
  is cached, a no-match included. A 403 or 429 stops the pass. More than ``--max-nominatim`` leftovers (default 2,000)
  and the pass doesn't run: the count is reported instead. A result is kept only when Nominatim's state is the row's
  state; otherwise it is recorded as ``state_mismatch`` and the center stays unplaced.

Run::

    python -m ingestion.geocode.backfill_job_resources --dry-run
    python -m ingestion.geocode.backfill_job_resources
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

import httpx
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
from .nominatim import NominatimBlocked, NominatimGeocoder

CENSUS = "census_batch"
NOMINATIM = "nominatim"

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS bronze.bronze_job_resource_geocode (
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

_BASE = """
SELECT 'ajc:' || r.source_record_id AS resource_id,
       nullif(btrim(r.record ->> 'Address1'), '') AS address,
       nullif(btrim(r.record ->> 'City'), '') AS city,
       upper(btrim(r.record ->> 'State')) AS state_code,
       left(btrim(coalesce(r.record ->> 'Zip Code', '')), 5) AS zip
FROM bronze.bronze_job_resource_raw r
"""

CENSUS_TARGETS_SQL = (
    _BASE
    + """
WHERE r.source_dataset = 'ajc'
  AND NOT EXISTS (SELECT 1 FROM bronze.bronze_job_resource_geocode g WHERE g.resource_id = 'ajc:' || r.source_record_id)
ORDER BY 1
"""
)

NOMINATIM_TARGETS_SQL = (
    _BASE
    + """
JOIN bronze.bronze_job_resource_geocode g ON g.resource_id = 'ajc:' || r.source_record_id
WHERE r.source_dataset = 'ajc' AND g.geocode_source = 'census_batch' AND g.match_status = 'no_match'
ORDER BY 1
"""
)

UPSERT_SQL = """
INSERT INTO bronze.bronze_job_resource_geocode
    (resource_id, query_text, latitude, longitude, match_status, matched_address, geocode_source, geocoded_at)
VALUES %s
ON CONFLICT (resource_id) DO UPDATE SET
    query_text = EXCLUDED.query_text, latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
    match_status = EXCLUDED.match_status, matched_address = EXCLUDED.matched_address,
    geocode_source = EXCLUDED.geocode_source, geocoded_at = EXCLUDED.geocoded_at
"""

STATE_NAMES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "district of columbia": "DC", "florida": "FL", "georgia": "GA",
    "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS",
    "kentucky": "KY", "louisiana": "LA", "maine": "ME", "maryland": "MD", "massachusetts": "MA",
    "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT",
    "nebraska": "NE", "nevada": "NV", "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM",
    "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK",
    "oregon": "OR", "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA",
    "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY", "puerto rico": "PR", "guam": "GU",
    "united states virgin islands": "VI", "american samoa": "AS", "northern mariana islands": "MP",
    "commonwealth of the northern mariana islands": "MP",
}  # fmt: skip


def state_name_to_code(name: str | None) -> str | None:
    return STATE_NAMES.get((name or "").strip().lower())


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
            street=self.address[:100],
            city=self.city[:50],
            state=self.state_code[:2],
            zip_code=self.zip_code[:5],
        )


def rows_to_targets(rows: list[tuple]) -> list[Target]:
    """Centers with a street, a city and a 2-letter state; the rest can't be asked about."""
    out = []
    for rid, addr, city, st, zip_ in rows:
        if addr and city and st and len(st) == 2:
            out.append(
                Target(
                    str(rid),
                    addr.strip(),
                    city.strip(),
                    st.strip(),
                    (zip_ or "").strip(),
                )
            )
    return out


def census_rows(
    targets: list[Target], results: list[CensusGeocodeResult]
) -> list[tuple]:
    by_id = {t.resource_id: t for t in targets}
    out = []
    for res in results:
        t = by_id.get(res.record_id)
        if t is None:
            continue
        ok = res.matched and res.latitude is not None and res.longitude is not None
        out.append(
            (
                t.resource_id, t.query_text,
                res.latitude if ok else None, res.longitude if ok else None,
                "match" if ok else "no_match", res.matched_address if ok else None, CENSUS,
            )
        )  # fmt: skip
    return out


def nominatim_row(t: Target, result) -> tuple:
    """One cache row for a Nominatim answer: a match only when the state is the center's own."""
    if result is None:
        return (t.resource_id, t.query_text, None, None, "no_match", None, NOMINATIM)
    if state_name_to_code(result.state) != t.state_code:
        return (
            t.resource_id,
            t.query_text,
            None,
            None,
            "state_mismatch",
            result.display_name,
            NOMINATIM,
        )
    return (
        t.resource_id,
        t.query_text,
        result.latitude,
        result.longitude,
        "match",
        result.display_name,
        NOMINATIM,
    )


def _save(conn, rows: list[tuple]) -> None:
    with conn, conn.cursor() as cur:
        psycopg2.extras.execute_values(
            cur, UPSERT_SQL, rows, template="(%s, %s, %s, %s, %s, %s, %s, now())"
        )


def census_pass(
    conn, *, dry_run: bool, limit: int | None, batch_size: int
) -> tuple[int, int]:
    with conn, conn.cursor() as cur:
        cur.execute(CENSUS_TARGETS_SQL)
        targets = rows_to_targets(cur.fetchall())
    if limit:
        targets = targets[:limit]
    logger.info("Census pass: {:,} centers to geocode", len(targets))
    if dry_run or not targets:
        return 0, len(targets)
    geocoder = CensusBatchGeocoder()
    matched = 0
    for start in range(0, len(targets), batch_size):
        chunk = targets[start : start + batch_size]
        try:
            results = geocoder.geocode_batch([t.to_census() for t in chunk])
        except (
            OSError
        ) as exc:  # transport error: leave unrecorded so the next run retries
            logger.warning(
                "Census batch {}-{} failed, not recorded: {}",
                start,
                start + len(chunk),
                exc,
            )
            continue
        rows = census_rows(chunk, results)
        _save(conn, rows)
        matched += sum(1 for r in rows if r[4] == "match")
    logger.success("Census matched {:,} of {:,}", matched, len(targets))
    return matched, len(targets)


def nominatim_pass(
    conn,
    *,
    dry_run: bool,
    max_leftovers: int,
    geocoder: NominatimGeocoder | None = None,
) -> tuple[int, int, bool]:
    """(matched, asked, ran). Doesn't run when there are more leftovers than ``max_leftovers``."""
    with conn, conn.cursor() as cur:
        cur.execute(NOMINATIM_TARGETS_SQL)
        targets = rows_to_targets(cur.fetchall())
    logger.info("Nominatim pass: {:,} Census misses not yet asked", len(targets))
    if len(targets) > max_leftovers:
        logger.warning(
            "{:,} leftovers is more than {:,}; not running Nominatim, report the count instead",
            len(targets),
            max_leftovers,
        )
        return 0, len(targets), False
    if dry_run or not targets:
        return 0, len(targets), False
    own = geocoder or NominatimGeocoder()
    matched = asked = 0
    try:
        for t in targets:
            try:
                result = own.geocode(t.query_text)
            except NominatimBlocked:
                logger.error(
                    "Nominatim blocked us; stopping the pass after {:,} requests", asked
                )
                break
            except (
                httpx.HTTPError
            ) as exc:  # transport error: leave unrecorded so the next run retries
                logger.warning(
                    "Nominatim failed for {}, not recorded: {}", t.resource_id, exc
                )
                continue
            asked += 1
            row = nominatim_row(t, result)
            _save(conn, [row])
            matched += row[4] == "match"
    finally:
        if geocoder is None:
            own.close()
    logger.success("Nominatim matched {:,} of {:,} asked", matched, asked)
    return matched, asked, True


def main() -> None:
    p = argparse.ArgumentParser(
        description="Geocode American Job Centers: Census, then Nominatim for misses (#2709)"
    )
    p.add_argument(
        "--dry-run", action="store_true", help="count what would be sent; send nothing"
    )
    p.add_argument(
        "--limit", type=int, default=None, help="Census pass: at most this many"
    )
    p.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help=f"Addresses per Census request (max {MAX_BATCH})",
    )
    p.add_argument(
        "--max-nominatim",
        type=int,
        default=2000,
        help="don't run Nominatim above this many leftovers",
    )
    p.add_argument("--skip-nominatim", action="store_true")
    args = p.parse_args()
    dsn = resolve_target_database_url("dev")
    logger.info("Target database: {}", dsn_host(dsn))
    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
        census_pass(
            conn,
            dry_run=args.dry_run,
            limit=args.limit,
            batch_size=min(args.batch_size, MAX_BATCH),
        )
        if not args.skip_nominatim:
            nominatim_pass(conn, dry_run=args.dry_run, max_leftovers=args.max_nominatim)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
