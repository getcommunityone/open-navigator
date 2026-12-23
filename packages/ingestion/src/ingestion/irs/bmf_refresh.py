"""Download the current IRS nonprofit list (EO Business Master File) and load it into bronze (#3789).

The IRS publishes four regional CSV files about once a month. This loads all four in one transaction: an organization
already in ``bronze.bronze_organizations_nonprofits_irs`` is updated in place (same ``id``), a new one is added, and no
row is removed. ``irs_list_date`` is the date of the newest list an organization appeared in, so an organization that
has left the IRS list keeps its older date and ``int_nonprofits_unified`` stops counting it.

    python -m ingestion.irs.bmf_refresh --download --dry-run   # download, check, change nothing
    python -m ingestion.irs.bmf_refresh --download             # download and load
    python -m ingestion.irs.bmf_refresh --dir data/cache/irs_bmf/2026-12-07

Files land in ``data/cache/irs_bmf/<IRS file date>/``. Public domain (U.S. government data).
"""

from __future__ import annotations

import argparse
import csv
import io
import tempfile
import time
from collections.abc import Iterator
from datetime import date
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
import psycopg2
from core_lib.db import resolve_target_database_url
from core_lib.db.lock_safe import ensure_columns
from core_lib.http.user_agent import honest_user_agent
from loguru import logger

BASE_URL = "https://www.irs.gov/pub/irs-soi"
REGIONS = ("eo1.csv", "eo2.csv", "eo3.csv", "eo4.csv")
CACHE_DIR = Path("data/cache/irs_bmf")
TABLE = "bronze.bronze_organizations_nonprofits_irs"
#: A list this much smaller than the one loaded is a broken download, not a real change.
MAX_SHRINK = 0.05

#: IRS column -> (bronze column, SQL type)
COLUMNS: dict[str, tuple[str, str]] = {
    "EIN": ("ein", "text"),
    "NAME": ("name", "text"),
    "ICO": ("ico", "text"),
    "STREET": ("street", "text"),
    "CITY": ("city", "text"),
    "STATE": ("state_code", "text"),
    "ZIP": ("zip_code", "text"),
    "GROUP": ("group_exemption", "text"),
    "SUBSECTION": ("subsection", "text"),
    "AFFILIATION": ("affiliation", "text"),
    "CLASSIFICATION": ("classification", "text"),
    "RULING": ("ruling", "text"),
    "DEDUCTIBILITY": ("deductibility", "text"),
    "FOUNDATION": ("foundation", "text"),
    "ACTIVITY": ("activity", "text"),
    "ORGANIZATION": ("organization", "text"),
    "STATUS": ("status", "text"),
    "TAX_PERIOD": ("tax_period", "text"),
    "ASSET_CD": ("asset_cd", "text"),
    "INCOME_CD": ("income_cd", "text"),
    "FILING_REQ_CD": ("filing_req_cd", "text"),
    "PF_FILING_REQ_CD": ("pf_filing_req_cd", "text"),
    "ACCT_PD": ("acct_pd", "text"),
    "ASSET_AMT": ("asset_amt", "bigint"),
    "INCOME_AMT": ("income_amt", "bigint"),
    "REVENUE_AMT": ("revenue_amt", "bigint"),
    "NTEE_CD": ("ntee_cd", "text"),
    "SORT_NAME": ("sort_name", "text"),
}
_NAMES = [name for name, _ in COLUMNS.values()]

NEW_COLUMNS = {"irs_list_date": "date"}  # added lock-safe, outside the load transaction (#2345)
STAGE_SQL = "CREATE TEMP TABLE irs_list ({}) ON COMMIT DROP".format(
    ", ".join(f"{name} {kind}" for name, kind in COLUMNS.values())
)
COPY_SQL = f"COPY irs_list ({', '.join(_NAMES)}) FROM STDIN WITH (FORMAT csv)"
UPSERT_SQL = f"""
INSERT INTO {TABLE} ({', '.join(_NAMES)}, irs_list_date)
SELECT {', '.join(_NAMES)}, %(list_date)s FROM irs_list
ON CONFLICT (ein) DO UPDATE SET
    {', '.join(f'{n} = EXCLUDED.{n}' for n in _NAMES if n != 'ein')},
    irs_list_date = EXCLUDED.irs_list_date,
    loaded_at = CURRENT_TIMESTAMP
"""


class BadList(ValueError):
    """The files don't look like a complete IRS list, so nothing is loaded."""


def download(cache_dir: Path = CACHE_DIR, client: httpx.Client | None = None, pause: float = 2.0) -> Path:
    """Fetch the four regional files, one at a time, into a folder named for the IRS file date."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": honest_user_agent()}, timeout=120, follow_redirects=True)
    dates: list[date] = []
    try:
        with tempfile.TemporaryDirectory(dir=cache_dir, prefix=".part-") as tmp:
            for i, region in enumerate(REGIONS):
                if i:
                    time.sleep(pause)
                with client.stream("GET", f"{BASE_URL}/{region}") as resp:
                    resp.raise_for_status()
                    modified = resp.headers.get("last-modified")
                    if not modified:
                        raise BadList(f"{region} came without a Last-Modified date")
                    dates.append(parsedate_to_datetime(modified).date())
                    with (Path(tmp) / region).open("wb") as fh:
                        for chunk in resp.iter_bytes():
                            fh.write(chunk)
                logger.info("{} downloaded, IRS file date {}", region, dates[-1])
            # The oldest of the four: no region is claimed to be newer than it is.
            folder = cache_dir / min(dates).isoformat()
            folder.mkdir(exist_ok=True)
            for region in REGIONS:
                (Path(tmp) / region).replace(folder / region)
    finally:
        if own:
            client.close()
    return folder


def newest_folder(cache_dir: Path = CACHE_DIR) -> Path:
    folders = [p for p in cache_dir.glob("????-??-??") if all((p / r).exists() for r in REGIONS)]
    if not folders:
        raise FileNotFoundError(f"No downloaded IRS list in {cache_dir}; run with --download")
    return max(folders, key=lambda p: p.name)


def read_rows(folder: Path) -> Iterator[list[str]]:
    """Each organization as trimmed values in ``COLUMNS`` order; a blank is an empty string (NULL in the COPY)."""
    seen: set[str] = set()
    for region in REGIONS:
        path = folder / region
        if not path.exists():
            raise BadList(f"{path} is missing")
        with path.open(encoding="latin-1", newline="") as fh:
            reader = csv.DictReader(fh)
            missing = set(COLUMNS) - set(reader.fieldnames or [])
            if missing:
                raise BadList(f"{region} has no column {', '.join(sorted(missing))}")
            before = len(seen)
            for rec in reader:
                row = [(rec[c] or "").strip() for c in COLUMNS]
                ein = row[0]
                if len(ein) != 9 or not ein.isdigit():
                    raise BadList(f"{region} line {reader.line_num}: {ein!r} is not an EIN")
                if ein in seen:
                    raise BadList(f"{region} line {reader.line_num}: EIN {ein} is listed twice")
                seen.add(ein)
                yield row
            if len(seen) == before:
                raise BadList(f"{region} has no organizations")


def check_size(new: int, loaded: int) -> None:
    if new < loaded * (1 - MAX_SHRINK):
        raise BadList(f"The new list has {new:,} organizations and the loaded one {loaded:,}: too large a drop")


def load(conn, folder: Path, list_date: date) -> dict[str, int]:
    """Load the list in one transaction. Any failure leaves the table as it was."""
    ensure_columns(conn, TABLE, NEW_COLUMNS)
    with conn, conn.cursor() as cur, tempfile.TemporaryFile("w+", encoding="utf-8", newline="") as buf:
        # csv writes a blank as an unquoted empty field, which COPY reads as NULL.
        writer = csv.writer(buf)
        count = 0
        for row in read_rows(folder):
            writer.writerow(row)
            count += 1
        buf.seek(0, io.SEEK_SET)

        cur.execute("SET LOCAL lock_timeout = '30s'")
        cur.execute(f"SELECT max(irs_list_date) FROM {TABLE}")
        newest = cur.fetchone()[0]
        if newest and list_date < newest:
            raise BadList(f"The list of {list_date} is older than the loaded one of {newest}")
        cur.execute(f"SELECT count(*) FROM {TABLE} WHERE irs_list_date IS NOT DISTINCT FROM %s", (newest,))
        loaded = cur.fetchone()[0]
        check_size(count, loaded)

        cur.execute(STAGE_SQL)
        cur.copy_expert(COPY_SQL, buf)
        cur.execute(f"SELECT count(*) FROM irs_list s WHERE NOT EXISTS (SELECT 1 FROM {TABLE} t WHERE t.ein = s.ein)")
        added = cur.fetchone()[0]
        cur.execute(UPSERT_SQL, {"list_date": list_date})
        cur.execute(f"SELECT count(*) FROM {TABLE} WHERE irs_list_date IS DISTINCT FROM %s", (list_date,))
        not_listed = cur.fetchone()[0]
    with conn, conn.cursor() as cur:
        cur.execute(f"ANALYZE {TABLE}")
    return {"listed": count, "added": added, "kept_but_not_listed": not_listed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--download", action="store_true", help="fetch the current files from irs.gov first")
    parser.add_argument("--dir", type=Path, help="folder named YYYY-MM-DD with eo1.csv to eo4.csv (default: newest)")
    parser.add_argument("--dry-run", action="store_true", help="check the files; don't touch the database")
    args = parser.parse_args(argv)
    if args.download and args.dir:
        parser.error("use --download or --dir, not both")

    folder = download() if args.download else (args.dir or newest_folder())
    list_date = date.fromisoformat(folder.name)
    if args.dry_run:
        logger.success("{:,} organizations in the IRS list of {}", sum(1 for _ in read_rows(folder)), list_date)
        return 0
    conn = psycopg2.connect(resolve_target_database_url("dev"))
    try:
        result = load(conn, folder, list_date)
    finally:
        conn.close()
    logger.success(
        "IRS list of {}: {:,} organizations, {:,} new; {:,} loaded earlier are no longer listed",
        list_date, result["listed"], result["added"], result["kept_but_not_listed"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
