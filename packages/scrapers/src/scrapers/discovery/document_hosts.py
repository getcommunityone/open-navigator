"""Count the outside sites where governments keep agendas and minutes (#4371).

The website survey saves an agenda, minutes or packet link on a host we have no reader for as page-link kind
``meeting_documents`` (:mod:`scrapers.discovery.page_links`). This report groups those links by host, so we can see which
document sites exist, how many governments use each, and which one is worth a reader next. It only reads the warehouse:
no website is fetched.

    python -m scrapers.discovery.document_hosts
    python -m scrapers.discovery.document_hosts --types county --states AL,GA --csv data/cache/data_center_survey/hosts.csv

A host listed here is not yet cleared to read. Its robots.txt and terms are checked first (AGENTS.md, Scraping).
"""

from __future__ import annotations

import argparse
import csv
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from loguru import logger

from scrapers.discovery.survey_meeting_sources import (
    LINK_TABLE,
    SELECTABLE_TYPES,
    parse_csv,
    warehouse_dsn,
)

COLUMNS = ("host", "governments", "counties", "states", "example_url")
# Public suffixes of two labels seen on government and vendor links ("co.example.us" is a government, not a suffix).
_TWO_LABEL_SUFFIXES = frozenset({"co.uk", "com.au", "s3.amazonaws.com", "blob.core.windows.net", "cloudfront.net"})


@dataclass
class HostCount:
    host: str
    governments: set[str] = field(default_factory=set)
    counties: set[str] = field(default_factory=set)
    states: set[str] = field(default_factory=set)
    example_url: str = ""

    def row(self) -> dict[str, Any]:
        return {
            "host": self.host, "governments": len(self.governments), "counties": len(self.counties),
            "states": len(self.states), "example_url": self.example_url,
        }


def vendor_host(url: str) -> str:
    """The vendor's domain for ``url``: ``public.powerdms.com`` and ``x.powerdms.com`` are both ``powerdms.com``.

    Google keeps its product name (``drive.google.com``), because the domain alone says nothing.
    """
    host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    if host.endswith(".google.com"):
        return host
    for suffix in _TWO_LABEL_SUFFIXES:
        if host == suffix or host.endswith("." + suffix):
            return suffix
    if re.search(r"\.[a-z]{2}\.us$", host):
        return host  # state and local .us names ("ci.example.mn.us") are whole governments
    return ".".join(host.split(".")[-2:])


def count_hosts(rows: Iterable[dict[str, Any]]) -> list[HostCount]:
    """Hosts by how many different governments link to them, most used first. A government counts once per host."""
    hosts: dict[str, HostCount] = {}
    for r in rows:
        name = vendor_host(r["url"])
        if not name:
            continue
        h = hosts.setdefault(name, HostCount(name))
        h.governments.add(r["jurisdiction_id"])
        if r.get("jurisdiction_type") == "county":
            h.counties.add(r["jurisdiction_id"])
        if r.get("state_code"):
            h.states.add(r["state_code"])
        h.example_url = h.example_url or r["url"]
    return sorted(hosts.values(), key=lambda h: (-len(h.governments), h.host))


def load_links(types: Sequence[str] = (), states: Sequence[str] = (), dsn: str | None = None,
               kind: str = "meeting_documents") -> list[dict[str, Any]]:
    import psycopg2

    sql = f"SELECT jurisdiction_id, jurisdiction_type, state_code, url FROM {LINK_TABLE} WHERE kind = %s"
    params: list[Any] = [kind]
    if types:
        sql += " AND jurisdiction_type = ANY(%s)"
        params.append(list(types))
    if states:
        sql += " AND state_code = ANY(%s)"
        params.append([s.upper() for s in states])
    conn = psycopg2.connect(dsn or warehouse_dsn())
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(sql + " ORDER BY jurisdiction_id, url", params)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()


def count_own_pages(types: Sequence[str] = (), states: Sequence[str] = (), dsn: str | None = None) -> int:
    """Governments with an agendas page on their own website (kind ``agenda_page``, #4379)."""
    return len({r["jurisdiction_id"] for r in load_links(types, states, dsn, kind="agenda_page")})


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--types", help=f"only these, comma-separated ({', '.join(SELECTABLE_TYPES)})")
    p.add_argument("--states", help="only these state codes, comma-separated")
    p.add_argument("--csv", type=Path, help="also write the whole list here")
    p.add_argument("--top", type=int, default=40, help="hosts to print (default 40)")
    args = p.parse_args(argv)
    types = parse_csv(args.types)
    if set(types) - set(SELECTABLE_TYPES):
        p.error(f"--types must be some of {', '.join(SELECTABLE_TYPES)}")
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    hosts = count_hosts(load_links(types, parse_csv(args.states)))
    print(f"{'host':40} {'governments':>11} {'counties':>8} {'states':>6}  example")
    for h in hosts[: args.top]:
        r = h.row()
        print(f"{r['host'][:40]:40} {r['governments']:>11,} {r['counties']:>8,} {r['states']:>6}  {r['example_url'][:90]}")
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS)
            w.writeheader()
            w.writerows(h.row() for h in hosts)
    print(f"Governments with an agendas page on their own website: {count_own_pages(types, parse_csv(args.states)):,}")
    logger.success("{:,} outside document hosts", len(hosts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
