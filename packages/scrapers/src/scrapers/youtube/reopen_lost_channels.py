"""Put places back in the Discover queue whose channel a stopped run found but never loaded (#4108).

Before #4108 a Discover run marked each place checked as it went and loaded a state's channels only after its last
place. A run that stopped in between left places that look checked, have no channel, and are skipped for 60 days. The run's
log still names them: a place with "Total channels found: N" and no finished load after it. The load ends with a
``{'loaded_ok': N, ...}`` line; a state with nothing to load ends at "Wrote N rows ... (0 with candidate channel_id)".

Lists them by default. ``--apply`` clears their two check stamps, so the next run reads their website and searches
again. Nothing else is changed. A place whose channel was loaded, or that was checked again since, is left alone.

    python -m scrapers.youtube.reopen_lost_channels data/cache/batch_jobs/launch_discover_*.log
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.youtube.discover_progress import COUNTIES_TABLE, MUNICIPALITIES_TABLE

_LINE = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) \| \w+\s*\| \S+ - (.*)$")
_PLACE = re.compile(r"^Discovering YouTube channels for (.+), ([A-Z]{2})$")
_FOUND = re.compile(r"Total channels found: (\d+)")
_NOTHING_TO_LOAD = re.compile(r"^Wrote \d+ rows to .*\(0 with candidate channel_id\)")
_LOADED = re.compile(r"^\{'loaded_ok': \d+")  # printed by the load step, with no log prefix


@dataclass(frozen=True)
class LostPlace:
    """``name`` has no " County": the log drops it, so it can match a county and a city."""

    name: str
    state: str
    first: datetime
    last: datetime


def lost_places(lines: Iterable[str]) -> list[LostPlace]:
    """Places with a channel found in a state the run never finished loading. Times are this machine's, as logged."""
    place: tuple[str, str, datetime] | None = None
    waiting: list[tuple[str, str, datetime]] = []
    last: datetime | None = None
    for line in lines:
        if _LOADED.match(line):
            waiting.clear()
            continue
        m = _LINE.match(line.rstrip("\n"))
        if not m:
            continue
        last = datetime.fromisoformat(m.group(1)).astimezone()
        message = m.group(2)
        if started := _PLACE.match(message):
            place = (started.group(1), started.group(2), last)
        elif (found := _FOUND.search(message)) and place:
            if int(found.group(1)):
                waiting.append(place)
            place = None
        elif _NOTHING_TO_LOAD.match(message):
            waiting.clear()
    return [LostPlace(name, state, first, last) for name, state, first in waiting if last]


_MATCH = """
    FROM intermediate.int_jurisdictions j
    WHERE s.usps = j.state_code
      AND s.geoid = j.geoid
      AND s.usps = %(state)s
      AND lower(btrim(replace(j.name, ' County', ''))) = lower(%(name)s)
      AND s.channel_checked_at BETWEEN %(first)s AND %(last)s
      AND COALESCE(NULLIF(s.youtube_channel_id, ''), NULLIF(s.youtube_channel_url, '')) IS NULL
      AND NOT EXISTS (
          SELECT 1 FROM intermediate.int_events_channels c WHERE c.jurisdiction_id = j.jurisdiction_id
      )
      AND NOT EXISTS (  -- loaded, but dbt hasn't rebuilt int_events_channels since
          SELECT 1 FROM bronze.bronze_events_channels b
          WHERE b.jurisdictions @> jsonb_build_array(jsonb_build_object('jurisdiction_id', j.jurisdiction_id))
      )
"""


def reopen(conn: Any, places: Iterable[LostPlace], *, apply: bool = False) -> list[str]:
    """Jurisdiction ids put back in the queue, or that ``apply`` would put back."""
    done: list[str] = []
    with conn.cursor() as cur:
        for place in places:
            params = {"state": place.state, "name": place.name, "first": place.first, "last": place.last}
            for table in (COUNTIES_TABLE, MUNICIPALITIES_TABLE):
                if apply:
                    cur.execute(
                        f"UPDATE {table} s SET channel_checked_at = NULL, site_checked_at = NULL {_MATCH}"
                        " RETURNING j.jurisdiction_id",
                        params,
                    )
                else:
                    cur.execute(
                        "SELECT j.jurisdiction_id " + _MATCH.replace("WHERE", f"CROSS JOIN {table} s WHERE", 1), params
                    )
                done.extend(str(r[0]) for r in cur.fetchall())
    if apply:
        conn.commit()
    return list(dict.fromkeys(done))


def main(argv: list[str] | None = None) -> int:
    import psycopg2

    from scrapers.youtube.load_missing_county_channels import resolve_database_url

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("logs", nargs="+", type=Path, help="Discover run logs to read (not one that is still running)")
    p.add_argument("--apply", action="store_true", help="clear the stamps (default: only list the places)")
    p.add_argument("--database-url", default="", help="Postgres URL override (default: the local dev warehouse)")
    args = p.parse_args(argv)

    places: list[LostPlace] = []
    for path in args.logs:
        with path.open(encoding="utf-8", errors="replace") as fh:
            found = lost_places(fh)
        if found:
            logger.info("{}: {} place(s) with a channel found and never loaded", path.name, len(found))
        places.extend(found)
    conn = psycopg2.connect(resolve_database_url(args.database_url, target="dev"))
    try:
        ids = reopen(conn, places, apply=args.apply)
    finally:
        conn.close()
    for jid in ids:
        logger.info("  {}", jid)
    if args.apply:
        logger.success("Put {} place(s) back in the Discover queue", len(ids))
    else:
        logger.info("{} place(s) would go back in the Discover queue (add --apply)", len(ids))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
