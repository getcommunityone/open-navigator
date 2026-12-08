"""Load the cached Texas Municipal League directory into bronze (#2520).

Reads the HTML that ``python -m scrapers.tml.directory`` cached under ``data/cache/tml/`` and upserts:

* ``bronze.bronze_tml_city`` (PK ``tml_city_id``): one row per city profile.
* ``bronze.bronze_tml_official`` (PK ``tml_city_id, tml_individual_id, title``, FK to the city): one row per
  (city, individual, title). Officials only; the phone and address are the city hall's, as the directory publishes.

Upsert on the primary key; nothing is ever dropped or emptied. Source: https://directory.tml.org/, found through
https://www.usa.gov/local-governments.

Run::

    python -m ingestion.tml.directory --dry-run
    python -m ingestion.tml.directory
"""

from __future__ import annotations

import argparse
import html as htmllib
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

_ROOT = Path(__file__).resolve().parents[5]
CACHE = _ROOT / "data" / "cache" / "tml"
BASE = "https://directory.tml.org"
CITY_TABLE = "bronze.bronze_tml_city"
OFFICIAL_TABLE = "bronze.bronze_tml_official"

DDL = [
    "create schema if not exists bronze",
    f"""create table if not exists {CITY_TABLE} (
        tml_city_id integer primary key,
        name text,
        county text,
        state_code char(2) not null default 'TX',
        state text not null default 'Texas',
        website_url text,
        region text,
        member_type text,
        address text,
        phone text,
        council_meeting text,
        year_incorporated integer,
        fiscal_year_start text,
        population integer,
        government_type text,
        source_url text,
        fetched_at timestamptz
    )""",
    f"""create table if not exists {OFFICIAL_TABLE} (
        tml_city_id integer not null references {CITY_TABLE} (tml_city_id),
        tml_individual_id integer not null,
        title text not null,
        name text,
        phone text,
        address text,
        source_url text,
        fetched_at timestamptz,
        primary key (tml_city_id, tml_individual_id, title)
    )""",
]

_TAG = re.compile(r"<[^>]+>")
_DT_DD = re.compile(r"<dt>\s*(.*?)\s*</dt>\s*<dd>(.*?)</dd>", re.DOTALL)
_H1 = re.compile(r"<h1[^>]*>(.*?)</h1>", re.DOTALL)
_INDIVIDUAL = re.compile(
    r'<div class="position">\s*(.*?)\s*</div>\s*<div class="name">\s*'
    r'<a href="/profile/individual/(\d+)">\s*(.*?)\s*</a>',
    re.DOTALL,
)


def _clean(fragment: str | None) -> str | None:
    if fragment is None:
        return None
    text = htmllib.unescape(_TAG.sub(" ", fragment))
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def _int(value: str | None) -> int | None:
    digits = re.sub(r"\D", "", value or "")
    return int(digits) if digits else None


def _fields(page: str) -> dict[str, str | None]:
    """The profile's ``<dt>label</dt><dd>value</dd>`` pairs (the officials block is read separately)."""
    return {
        (_clean(k) or "").rstrip(":"): _clean(v)
        for k, v in _DT_DD.findall(page)
        if "individuals" not in v
    }


def parse_city(city_id: int, page: str, fetched_at: datetime) -> dict:
    f = _fields(page)
    h1 = _H1.search(page)
    website = re.search(r'<dt>\s*Website:.*?<a href="([^"]+)"', page, re.DOTALL)
    return {
        "tml_city_id": city_id,
        "name": _clean(h1.group(1)) if h1 else None,
        "county": f.get("County"),
        "state_code": "TX",
        "state": "Texas",
        "website_url": website.group(1).strip() if website else None,
        "region": f.get("Region"),
        "member_type": f.get("Member Type"),
        "address": f.get("Address"),
        "phone": f.get("Phone"),
        "council_meeting": f.get("Council Date"),
        "year_incorporated": _int(f.get("Year Incorporated")),
        "fiscal_year_start": f.get("Fiscal Year Start"),
        "population": _int(f.get("Population")),
        "government_type": f.get("Government Type"),
        "source_url": f"{BASE}/profile/city/{city_id}",
        "fetched_at": fetched_at,
    }


def parse_city_officials(page: str) -> list[tuple[int, str, str]]:
    """(individual id, title, name) for each official listed on a city profile."""
    out = []
    for title, iid, name in _INDIVIDUAL.findall(page):
        t, n = _clean(title), _clean(name)
        if t and n:
            out.append((int(iid), t, n))
    return out


def parse_individual(page: str) -> dict:
    """Name, title and the city hall phone/address on an individual profile."""
    f = _fields(page)
    h1 = _H1.search(page)
    subtitles = (
        re.findall(r'<span class="subtitle">(.*?)</span>', h1.group(1), re.DOTALL)
        if h1
        else []
    )
    name = _clean(re.split(r"<span", h1.group(1), maxsplit=1)[0]) if h1 else None
    return {
        "name": name,
        "city": _clean(subtitles[0]) if subtitles else None,
        "title": _clean(subtitles[1]) if len(subtitles) > 1 else None,
        "phone": f.get("Phone"),
        "address": f.get("Address"),
    }


def _mtime(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime, UTC)


def parse_cache(cache: Path = CACHE) -> tuple[list[dict], list[dict]]:
    cities: list[dict] = []
    officials: list[dict] = []
    for path in sorted((cache / "city").glob("*.html"), key=lambda p: int(p.stem)):
        cid = int(path.stem)
        page = path.read_text(encoding="utf-8")
        city = parse_city(cid, page, _mtime(path))
        if not city["name"]:
            logger.warning("City {}: no name, skipped", cid)
            continue
        cities.append(city)
        rows: dict[tuple[int, str], dict] = {}
        for iid, title, name in parse_city_officials(page):
            ind_path = cache / "individual" / f"{iid}.html"
            ind = (
                parse_individual(ind_path.read_text(encoding="utf-8"))
                if ind_path.exists()
                else {}
            )
            rows[(iid, title)] = {
                "tml_city_id": cid,
                "tml_individual_id": iid,
                "title": title,
                "name": name,
                "phone": ind.get("phone") or city["phone"],
                "address": ind.get("address") or city["address"],
                "source_url": f"{BASE}/profile/individual/{iid}",
                "fetched_at": _mtime(ind_path)
                if ind_path.exists()
                else city["fetched_at"],
            }
        officials.extend(rows.values())
    return cities, officials


def upsert(conn, table: str, rows: list[dict], keys: tuple[str, ...]) -> int:
    from psycopg2.extras import execute_values

    if not rows:
        return 0
    cols = list(rows[0])
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c not in keys)
    sql = (
        f"insert into {table} ({', '.join(cols)}) values %s "
        f"on conflict ({', '.join(keys)}) do update set {updates}"
    )
    with conn.cursor() as cur:
        execute_values(
            cur, sql, [tuple(r[c] for c in cols) for r in rows], page_size=1000
        )
    return len(rows)


def run(cache: Path = CACHE, dry_run: bool = False) -> tuple[int, int]:
    cities, officials = parse_cache(cache)
    logger.info("Parsed {:,} cities and {:,} officials", len(cities), len(officials))
    if dry_run:
        logger.success("Dry run: nothing written")
        return len(cities), len(officials)
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
        upsert(conn, CITY_TABLE, cities, ("tml_city_id",))
        upsert(
            conn,
            OFFICIAL_TABLE,
            officials,
            ("tml_city_id", "tml_individual_id", "title"),
        )
        conn.commit()
    finally:
        conn.close()
    logger.success("Upserted {:,} cities, {:,} officials", len(cities), len(officials))
    return len(cities), len(officials)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=CACHE)
    ap.add_argument(
        "--dry-run", action="store_true", help="Parse the cache, write nothing"
    )
    args = ap.parse_args(argv)
    load_dotenv(_ROOT / ".env")
    run(args.cache, args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
