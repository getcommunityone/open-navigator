"""Newly elected mayors, from archive.org's copy of the U.S. Conference of Mayors' election results page (#5913).

The Conference's site answers automated reading with a 403. archive.org keeps dated copies of its results page, which lists the
cities whose mayor changed: the city, the mayor before, the election date, and the winner or a note ("Runoff: A vs. B").

Usage:
    python -m scrapers.uscm.election_winners                          # read and count only
    python -m scrapers.uscm.election_winners --apply                  # save to bronze
    python -m scrapers.uscm.election_winners --copy 20261112051531    # another copy, by its archive.org time

One request per run, named open-navigator; archive.org is tried from the home line when the VPN drops the connection.
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.uscm.state_names import STATE_FULL_NAME

TABLE = "bronze.bronze_uscm_mayor_election"
RESULTS_PAGE = "https://www.usmayors.org/elections/election-results-2/"
#: The newest copy on archive.org on 2026-12-31.
NEWEST_COPY = "20261112051531"

CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    state_code        text NOT NULL,
    municipality_name text NOT NULL,
    election_date     date NOT NULL,
    current_mayor_raw text,
    winner_raw        text,
    source_url        text NOT NULL,
    copied_at         timestamptz NOT NULL,
    fetched_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (state_code, municipality_name, election_date)
)
"""

#: A newer copy replaces what an older one said about the same election, never the other way round.
UPSERT_SQL = f"""
INSERT INTO {TABLE} AS t
    (state_code, municipality_name, election_date, current_mayor_raw, winner_raw, source_url, copied_at)
VALUES (%s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (state_code, municipality_name, election_date) DO UPDATE SET
    current_mayor_raw = EXCLUDED.current_mayor_raw, winner_raw = EXCLUDED.winner_raw,
    source_url = EXCLUDED.source_url, copied_at = EXCLUDED.copied_at, fetched_at = now()
WHERE t.copied_at <= EXCLUDED.copied_at
"""

_STATE_CODES = {name.lower(): code for code, name in STATE_FULL_NAME.items()}


@dataclass(frozen=True)
class ElectionRow:
    state_code: str
    municipality_name: str
    election_date: date
    current_mayor_raw: str | None
    winner_raw: str | None


def copy_url(copy: str) -> str:
    """The address of one archive.org copy, as the page was saved."""
    if not re.fullmatch(r"\d{14}", copy):
        raise ValueError("A copy is named by archive.org's 14-digit time, such as 20261112051531.")
    return f"https://web.archive.org/web/{copy}id_/{RESULTS_PAGE}"


def copy_time(copy: str) -> datetime:
    return datetime.strptime(copy, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def parse_results(html: str) -> list[ElectionRow]:
    """Every city on the page. A state's name is a row of its own; each city under it has five cells."""
    table = BeautifulSoup(html, "lxml").find("table")
    rows: list[ElectionRow] = []
    state: str | None = None
    for tr in table.find_all("tr") if table else []:
        cells = [" ".join(c.get_text(" ").split()) for c in tr.find_all(["td", "th"], recursive=False)]
        if len(cells) == 1 and cells[0]:
            state = _STATE_CODES.get(cells[0].lower())
        if len(cells) != 5 or state is None:
            continue
        city, mayor, _population, day, winner = cells
        try:
            held = datetime.strptime(day, "%m/%d/%Y").date()
        except ValueError:
            continue
        # "Independence (KY)": the state is already on the row.
        city = re.sub(r"\s*\([A-Z]{2}\)$", "", city)
        if city:
            rows.append(ElectionRow(state, city, held, mayor or None, winner or None))
    return rows


def fetch(copy: str) -> str:
    import httpx
    from core_lib.http import USER_AGENT

    from scrapers.net.direct import get_with_direct_fallback

    with httpx.Client(timeout=60, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        response = get_with_direct_fallback(client, copy_url(copy))
    response.raise_for_status()
    return response.text


def save(conn, rows: Sequence[ElectionRow], copy: str) -> None:
    with conn, conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
        cur.executemany(
            UPSERT_SQL,
            [
                (r.state_code, r.municipality_name, r.election_date, r.current_mayor_raw, r.winner_raw, copy_url(copy), copy_time(copy))
                for r in rows
            ],
        )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--copy", default=NEWEST_COPY, help=f"archive.org's 14-digit time of the copy (default {NEWEST_COPY})")
    ap.add_argument("--apply", action="store_true", help="save to bronze (default: read and count only)")
    ap.add_argument("--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)")
    args = ap.parse_args(argv)

    rows = parse_results(fetch(args.copy))
    if not rows:
        logger.error("No elections read from the copy, nothing saved.")
        return 1
    logger.info("{} elections, {} with a winner or a note", len(rows), sum(r.winner_raw is not None for r in rows))
    if args.apply:
        import psycopg2
        from dotenv import load_dotenv

        from scrapers.venues.bronze import local_dsn

        load_dotenv()
        conn = psycopg2.connect(local_dsn(args.dsn))
        try:
            save(conn, rows, args.copy)
        finally:
            conn.close()
        logger.success("Saved {} elections", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
