"""Land CMS NPPES dental providers (practice location only) in bronze (#2549).

    python -m ingestion.nppes.dentists --zip data/cache/nppes/NPPES_Data_Dissemination_....zip
    python -m ingestion.nppes.dentists --download            # fetch the monthly file first
    python -m ingestion.nppes.dentists --zip FILE --dry-run  # parse and count, write nothing

Source: CMS NPPES monthly data dissemination (https://download.cms.gov/nppes/NPI_Files.html),
public U.S. government data. The zip is about 1 GB, so the main ``npidata_pfile_*.csv`` is
stream-parsed one row at a time and never extracted to disk.

Kept: active providers (no NPI deactivation date, or reactivated after it) with any taxonomy
code starting ``1223`` (dentists, dental specialists; includes ``122300000X``). Of each row we
keep only the NPI, entity type, the legal business name (organizations) or the credential and
taxonomy codes, and the PRACTICE LOCATION address (city, state, 5-digit ZIP, street). We never
read or keep the mailing address, an individual's name, or any other personal field: a private
person is never enriched (AGENTS.md, Privacy). The county comes later, in dbt, from the ZIP
crosswalk (``bronze_jurisdictions_zip_county``).

Lands ``bronze.bronze_nppes_dentist`` (PK ``npi``) with ``source_file`` and ``source_url``.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn

NPI_FILES_URL = "https://download.cms.gov/nppes/"
CACHE_DIR = Path("data/cache/nppes")
TABLE = "bronze.bronze_nppes_dentist"
DATA_MEMBER = re.compile(r"^npidata_pfile_\d{8}-\d{8}\.csv$", re.IGNORECASE)

TAXONOMY_COLS = [f"Healthcare Provider Taxonomy Code_{i}" for i in range(1, 16)]
PRACTICE_COLS = {
    "street": "Provider First Line Business Practice Location Address",
    "street2": "Provider Second Line Business Practice Location Address",
    "city": "Provider Business Practice Location Address City Name",
    "state_code": "Provider Business Practice Location Address State Name",
    "zip": "Provider Business Practice Location Address Postal Code",
    "country": "Provider Business Practice Location Address Country Code (If outside U.S.)",
}
REQUIRED = (
    "NPI",
    "Entity Type Code",
    "NPI Deactivation Date",
    "NPI Reactivation Date",
    *PRACTICE_COLS.values(),
    *TAXONOMY_COLS[:2],
)


class FeedError(ValueError):
    """The file isn't the NPPES CSV this loader expects."""


def is_dental_taxonomy(code: str) -> bool:
    return (code or "").strip().upper().startswith("1223")


def is_active(row: dict) -> bool:
    """No deactivation date, or reactivated (NPPES blanks the deactivation on reactivation)."""
    return not (row.get("NPI Deactivation Date") or "").strip() or bool(
        (row.get("NPI Reactivation Date") or "").strip()
    )


def to_bronze(row: dict) -> dict | None:
    """The practice-location-only record for an active dental provider, else None."""
    if not is_active(row):
        return None
    codes = [(row.get(c) or "").strip().upper() for c in TAXONOMY_COLS]
    dental = [c for c in codes if is_dental_taxonomy(c)]
    if not dental:
        return None
    npi = (row.get("NPI") or "").strip()
    if not re.fullmatch(r"\d{10}", npi):
        return None
    zip5 = re.sub(r"\D", "", row.get(PRACTICE_COLS["zip"]) or "")[:5]
    country = (row.get(PRACTICE_COLS["country"]) or "").strip().upper()
    state = (row.get(PRACTICE_COLS["state_code"]) or "").strip().upper()
    if (
        country not in ("", "US")
        or len(zip5) != 5
        or not re.fullmatch(r"[A-Z]{2}", state)
    ):
        return None  # outside the U.S. or no usable practice location
    entity = (row.get("Entity Type Code") or "").strip()
    return {
        "npi": npi,
        "entity_type": {"1": "individual", "2": "organization"}.get(
            entity, entity or None
        ),
        # An organization's legal business name is public; an individual's name is not kept.
        "organization_name": (
            row.get("Provider Organization Name (Legal Business Name)") or ""
        ).strip()
        or None
        if entity == "2"
        else None,
        "taxonomy_codes": sorted(set(dental)),
        "all_taxonomy_codes": [c for c in codes if c],
        "practice_street": (row.get(PRACTICE_COLS["street"]) or "").strip() or None,
        "practice_city": (row.get(PRACTICE_COLS["city"]) or "").strip().title() or None,
        "practice_state_code": state,
        "practice_zip": zip5,
        "enumeration_date": (row.get("Provider Enumeration Date") or "").strip()
        or None,
        "last_update_date": (row.get("Last Update Date") or "").strip() or None,
    }


def iter_dentists(zip_path: Path):
    """Yield (record, rows_scanned) streaming the data CSV inside the zip."""
    with zipfile.ZipFile(zip_path) as zf:
        members = [n for n in zf.namelist() if DATA_MEMBER.match(Path(n).name)]
        if not members:
            raise FeedError(f"no npidata_pfile_*.csv in {zip_path.name}")
        with zf.open(members[0]) as raw:
            reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
            missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                raise FeedError(
                    f"columns missing: {missing}; NPPES may have changed the file."
                )
            for n, row in enumerate(reader, 1):
                rec = to_bronze(row)
                if rec:
                    yield rec, n


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        npi                  char(10)    PRIMARY KEY,
        entity_type          text,
        organization_name    text,
        taxonomy_codes       text[]      NOT NULL,
        practice_street      text,
        practice_city        text,
        practice_state_code  char(2)     NOT NULL,
        practice_zip         char(5)     NOT NULL,
        enumeration_date     text,
        last_update_date     text,
        source_file          text        NOT NULL,
        source_url           text        NOT NULL,
        fetched_at           timestamptz NOT NULL
    );
"""
COLS = [
    "npi",
    "entity_type",
    "organization_name",
    "taxonomy_codes",
    "practice_street",
    "practice_city",
    "practice_state_code",
    "practice_zip",
    "enumeration_date",
    "last_update_date",
]
UPSERT_SQL = f"""
    INSERT INTO {TABLE} ({", ".join(COLS)}, source_file, source_url, fetched_at) VALUES %s
    ON CONFLICT (npi) DO UPDATE SET {", ".join(f"{c} = EXCLUDED.{c}" for c in COLS[1:])},
        source_file = EXCLUDED.source_file, source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at
"""


def download(cache_dir: Path, name: str) -> Path:
    import httpx

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / name
    with (
        httpx.Client(
            timeout=600.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as c,
        c.stream("GET", NPI_FILES_URL + name) as resp,
    ):
        resp.raise_for_status()
        with target.open("wb") as fh:
            for chunk in resp.iter_bytes(1 << 20):
                fh.write(chunk)
    logger.info("Downloaded {} ({:,} bytes)", name, target.stat().st_size)
    return target


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[5] / ".env")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--zip", type=Path, help="A downloaded NPPES_Data_Dissemination_*.zip"
    )
    p.add_argument(
        "--download",
        metavar="FILE_NAME",
        help="Download this file name from download.cms.gov/nppes/ first",
    )
    p.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--dsn", default="")
    a = p.parse_args(argv)
    path = download(a.cache_dir, a.download) if a.download else a.zip
    if not path or not path.exists():
        logger.error("give --zip FILE or --download FILE_NAME")
        return 2
    seen_at = datetime.now(UTC)
    rows, scanned = [], 0
    try:
        for rec, scanned in iter_dentists(path):
            rows.append(rec)
    except FeedError as e:
        logger.error(str(e))
        return 3
    logger.info(
        "{}: {:,} active dental providers in {:,} rows", path.name, len(rows), scanned
    )
    if a.dry_run:
        logger.success("Dry run: nothing written")
        return 0
    import psycopg2
    from psycopg2.extras import execute_values

    url = NPI_FILES_URL + path.name
    tuples = [tuple(r[c] for c in COLS) + (path.name, url, seen_at) for r in rows]
    with psycopg2.connect(_dsn(a.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        execute_values(cur, UPSERT_SQL, tuples, page_size=5000)
        cur.execute(
            f"SELECT count(*) FROM {TABLE} WHERE source_file = %s", (path.name,)
        )
        n = cur.fetchone()[0]
        conn.commit()
    logger.success(
        "Loaded {:,} dental providers into {} (verified {:,} rows)", len(rows), TABLE, n
    )
    return 0 if n == len(rows) else 4


if __name__ == "__main__":
    raise SystemExit(main())
