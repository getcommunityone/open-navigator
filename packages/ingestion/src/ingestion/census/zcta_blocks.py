"""Load Census 2020 blocks with their ZIP area, city, township, school district and population into bronze.

    python -m ingestion.census.zcta_blocks                 # every state, resumes by skipping loaded states
    python -m ingestion.census.zcta_blocks --states 10 01  # by state FIPS
    python -m ingestion.census.zcta_blocks --refresh       # reload states already loaded

Why (#2927): to resolve a ZIP to its city, county and school district without asking, we need the share of the ZIP's
people inside each one. Area shares mislead (a large rural part against a dense city part); 2020 blocks give the
population split exactly. All sources are Census Bureau public files (government sites, fetched politely):

- ZIP area of each block: rel2020 `tab20_zcta520_tabblock20_natl.txt` (1 GB, downloaded once, split by state).
  2020 ZCTAs are built from whole blocks; a block with no ZCTA (water, empty land) has a null zcta.
- City (incorporated place or CDP), county subdivision and school districts of each block: the 2020 Block Assignment
  Files, `baf2020/BlockAssign_ST<fips>_<ST>.zip`.
- Population: the 2020 redistricting data (P1_001N) from the Census API, one call per state (needs CENSUS_API_KEY).

Bronze keeps codes as given; the jurisdiction match and the shares are built in dbt.
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import time
import zipfile
from pathlib import Path

import httpx
from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine

USER_AGENT = "open-navigator (civic data research; https://github.com/getcommunityone/open-navigator)"
REL_URL = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_tabblock20_natl.txt"
BAF_DIR = "https://www2.census.gov/geo/docs/maps-data/data/baf2020/"
PL_URL = "https://api.census.gov/data/2020/dec/pl"
CACHE = Path("data/cache/census/blocks2020")
TABLE = "bronze.bronze_census_block_2020"
SOURCE_YEAR = 2020

COLS = [
    "block_geoid", "state_fips", "county_fips", "zcta", "place_fips", "cousub_fips",
    "sd_unified", "sd_elementary", "sd_secondary", "population", "source_year",
]

DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        block_geoid TEXT PRIMARY KEY,
        state_fips TEXT NOT NULL,
        county_fips TEXT NOT NULL,
        zcta TEXT,
        place_fips TEXT,
        cousub_fips TEXT,
        sd_unified TEXT,
        sd_elementary TEXT,
        sd_secondary TEXT,
        population INTEGER,
        source_year INTEGER NOT NULL,
        ingested_at TIMESTAMP DEFAULT NOW()
    )""",
    f"CREATE INDEX IF NOT EXISTS bronze_census_block_2020_zcta_idx ON {TABLE} (zcta)",
    f"CREATE INDEX IF NOT EXISTS bronze_census_block_2020_state_idx ON {TABLE} (state_fips)",
]

# Block Assignment File suffix -> our column.
BAF_FILES = {
    "INCPLACE_CDP": "place_fips",
    "MCD": "cousub_fips",  # county subdivisions (townships) are in the _MCD file
    "SDUNI": "sd_unified",
    "SDELM": "sd_elementary",
    "SDSEC": "sd_secondary",
}


class Polite:
    """One request at a time, a pause between them, retries on 5xx and dropped connections; stops on 403/429."""

    def __init__(self, pause: float = 1.0):
        self.client = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=300, follow_redirects=True)
        self.pause = pause

    def get(self, url: str, **params) -> httpx.Response:
        for attempt in range(4):
            time.sleep(self.pause)
            try:
                r = self.client.get(url, params=params or None)
            except httpx.TransportError as e:
                logger.warning("{} on {}; retry {}", type(e).__name__, url, attempt + 1)
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code in (403, 429):
                raise RuntimeError(f"{r.status_code} from {url}: stopping (AGENTS.md scraping rules)")
            if r.status_code >= 500:
                logger.warning("{} on {}; retry {}", r.status_code, url, attempt + 1)
                time.sleep(5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        raise RuntimeError(f"gave up on {url}")

    def download(self, url: str, dest: Path) -> Path:
        if dest.exists():
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        logger.info("Downloading {}", url)
        with self.client.stream("GET", url) as r:
            r.raise_for_status()
            with tmp.open("wb") as f:
                for chunk in r.iter_bytes(1 << 20):
                    f.write(chunk)
        tmp.rename(dest)
        return dest


def split_rel_by_state(rel_path: Path, out_dir: Path) -> None:
    """Stream the national file into state_<fips>.tsv files of block_geoid, zcta, land area part."""
    done = out_dir / "_done"
    if done.exists():
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    handles: dict[str, object] = {}
    try:
        with rel_path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter="|"):
                block = row["GEOID_TABBLOCK_20"]
                if not block:
                    continue
                fips = block[:2]
                if fips not in handles:
                    handles[fips] = (out_dir / f"state_{fips}.tsv").open("w")
                handles[fips].write(f"{block}\t{row['GEOID_ZCTA5_20'] or ''}\t{row['AREALAND_PART'] or 0}\n")
    finally:
        for h in handles.values():
            h.close()
    done.write_text("ok")
    logger.success("Split the block-to-ZCTA file into {} states", len(handles))


def read_state_zcta(out_dir: Path, fips: str) -> dict[str, str | None]:
    """block -> zcta; a block listed with more than one ZCTA keeps the one with the largest land part."""
    path = out_dir / f"state_{fips}.tsv"
    if not path.exists():
        return {}
    best: dict[str, tuple[str, int]] = {}
    for line in path.read_text().splitlines():
        block, zcta, part = line.split("\t")
        cur = best.get(block)
        if cur is None or (zcta and (not cur[0] or int(part) > cur[1])):
            best[block] = (zcta, int(part))
    return {b: (z or None) for b, (z, _) in best.items()}


def parse_baf(data: bytes) -> dict[str, dict[str, str | None]]:
    """block -> {column: code} from one state's Block Assignment File zip."""
    out: dict[str, dict[str, str | None]] = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            col = next((c for suffix, c in BAF_FILES.items() if name.endswith(f"_{suffix}.txt")), None)
            if not col:
                continue
            reader = csv.reader(io.StringIO(z.read(name).decode("utf-8-sig")), delimiter="|")
            header = next(reader)
            code_i = 1 if col != "cousub_fips" else header.index("COUSUBFP")
            for row in reader:
                if row:
                    out.setdefault(row[0], {})[col] = row[code_i].strip() or None
    return out


def parse_pl(rows: list[list[str]]) -> dict[str, int]:
    """block -> population from the Census API's [header, rows...] answer."""
    h = rows[0]
    i = {k: h.index(k) for k in ("P1_001N", "state", "county", "tract", "block")}
    return {r[i["state"]] + r[i["county"]] + r[i["tract"]] + r[i["block"]]: int(r[i["P1_001N"]]) for r in rows[1:]}


def state_rows(fips: str, zctas: dict, baf: dict, pop: dict) -> list[tuple]:
    blocks = set(baf) | set(pop) | set(zctas)
    out = []
    for b in sorted(blocks):
        a = baf.get(b, {})
        out.append((
            b, b[:2], b[2:5], zctas.get(b), a.get("place_fips"), a.get("cousub_fips"),
            a.get("sd_unified"), a.get("sd_elementary"), a.get("sd_secondary"), pop.get(b), SOURCE_YEAR,
        ))
    return out


def baf_states(http: Polite) -> list[tuple[str, str]]:
    """(fips, abbreviation) for every BlockAssign_ST<fips>_<ST>.zip the Census lists."""
    html = http.get(BAF_DIR).text
    return sorted(set(re.findall(r"BlockAssign_ST(\d{2})_([A-Z]{2})\.zip", html)))


def copy_rows(engine, rows: list[tuple]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n")
    for r in rows:
        w.writerow(["\\N" if v is None else v for v in r])
    buf.seek(0)
    raw = engine.raw_connection()
    try:
        with raw.cursor() as cur:
            cur.copy_expert(f"COPY {TABLE} ({', '.join(COLS)}) FROM STDIN WITH (FORMAT text)", buf)
        raw.commit()
    finally:
        raw.close()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load Census 2020 blocks (ZIP area, place, school districts, population)")
    p.add_argument("--states", nargs="*", help="State FIPS codes (default: every state in the BAF directory)")
    p.add_argument("--refresh", action="store_true", help="Reload states already loaded")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        raise SystemExit("Set CENSUS_API_KEY (the Census API needs a key for block-level calls)")
    http = Polite()
    rel = http.download(REL_URL, CACHE / "tab20_zcta520_tabblock20_natl.txt")
    split_rel_by_state(rel, CACHE / "zcta_by_state")

    states = [s for s in baf_states(http) if not a.states or s[0] in a.states]
    engine = None if a.dry_run else get_engine()
    loaded: set[str] = set()
    if engine is not None:
        with engine.begin() as cx:
            for stmt in DDL:
                cx.execute(text(stmt))
            loaded = {r[0] for r in cx.execute(text(f"SELECT DISTINCT state_fips FROM {TABLE}"))}

    for fips, abbr in states:
        if fips in loaded and not a.refresh:
            logger.info("{} ({}) already loaded; skipping", abbr, fips)
            continue
        baf_zip = http.download(f"{BAF_DIR}BlockAssign_ST{fips}_{abbr}.zip", CACHE / "baf" / f"{abbr}.zip")
        baf = parse_baf(baf_zip.read_bytes())
        pl = http.get(PL_URL, get="P1_001N", **{"for": "block:*"}, key=key,
                      **{"in": f"state:{fips} county:* tract:*"}).json()
        pop = parse_pl(pl)
        rows = state_rows(fips, read_state_zcta(CACHE / "zcta_by_state", fips), baf, pop)
        logger.info("{} ({}): {:,} blocks, {:,} people", abbr, fips, len(rows), sum(pop.values()))
        if engine is None:
            continue
        with engine.begin() as cx:
            cx.execute(text(f"DELETE FROM {TABLE} WHERE state_fips = :f"), {"f": fips})
        copy_rows(engine, rows)
        logger.success("Loaded {} ({})", abbr, fips)

    if engine is not None:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as cx:
            cx.execute(text(f"ANALYZE {TABLE}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
