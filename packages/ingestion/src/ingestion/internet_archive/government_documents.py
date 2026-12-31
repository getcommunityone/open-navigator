"""Agendas and minutes on government websites, as the Wayback Machine holds them (#5717).

    python -m ingestion.internet_archive.government_documents --places places.csv --out DIR

``--places`` is a CSV with ``jurisdiction_id`` and ``website_host``, the website as we hold it: a host or a full
address. For each place the Wayback Machine's CDX API is asked once for every address that it captured successfully
from 2025 on and whose address says agenda or minutes (one line per address, at most 500). A website that is a folder
(``in.gov/towns/argos/``) is asked about that folder only; otherwise the whole domain is asked. A shared domain with
no folder, and a site another place in the list also has, are left out and logged. It writes to a new ``--out``
folder:

* ``documents.csv``: ``jurisdiction_id, original_url, capture_time, mime_type``
* ``places.csv``: for each place asked, whether it was read, how many addresses and how long it took
* ``summary.json``: the counts

A capture from 2025 on can be an older document, so the summary also counts the places with an address that names 2025
or later, and those with an address that is clearly one meeting's agenda, minutes or packet. Nothing is downloaded
beyond the list of addresses. No database and no secrets.

Manners (from ``local_news``; AGENTS.md, "Scraping"): every request names ``open-navigator``, one at a time, at least
``DELAY`` seconds apart. A 429 with a short Retry-After is waited out once. A 403, a second 429 (or one that gives no
wait), or three refused connections in a row stop the run (exit 3) with everything read so far written.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import httpx
from loguru import logger
from scrapers.net.public_dns import public_dns_transport

from ingestion.internet_archive.local_news import (
    CDX_URL,
    CONNECT_FAILS,
    DELAY,
    USER_AGENT,
    Blocked,
    Wayback,
)
from ingestion.internet_archive.meeting_links import (
    SHARED_HOSTS,
    SITE_BUILDERS,
    host_of,
    is_never_host,
    meeting_links,
)

FROM_YEAR = "2025"
LIMIT = 500
MAX_FAILURES_IN_A_ROW = 10
DOCUMENT_TYPES = (
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
)
# An address that names 2025 or later: "2026", "20260105" or "01052026". Two-digit years aren't counted.
_RECENT_YEAR = re.compile(
    r"(?<!\d)(?:202[5-9](?:(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))?"
    r"|(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])202[5-9])(?!\d)"
)

# A website address that names the front page is still the whole site.
_FRONT_PAGE = re.compile(r"/(?:(?:index|default|home)(?:\.(?:html?|php|aspx?|cfm))?)?/?$")

DOCUMENT_COLUMNS = ("jurisdiction_id", "original_url", "capture_time", "mime_type")
PLACE_COLUMNS = ("jurisdiction_id", "website_host", "status", "addresses", "seconds", "note")


@dataclass(frozen=True)
class Place:
    jurisdiction_id: str
    host: str
    path: str = ""  # the website's folder ("/towns/argos/"); "" means the whole domain is the place's


@dataclass(frozen=True)
class Capture:
    original_url: str
    capture_time: str
    mime_type: str


class StrictWayback(Wayback):
    """The local news reader's client, with no second chance after a 403 or three refused connections."""

    def get(
        self,
        url: str,
        params: dict[str, Any] | list[tuple[str, Any]] | None = None,
        retried: bool = False,
    ) -> httpx.Response:
        resp = super().get(url, params, retried)
        if resp.status_code == 403:
            raise Blocked(f"403 from the Wayback Machine ({url})")
        return resp

    def _refused(self, url: str, exc: Exception) -> None:
        self._connect_fails += 1
        if self._connect_fails >= CONNECT_FAILS:
            raise Blocked(
                f"{self._connect_fails} refused connections in a row ({url}: {type(exc).__name__})"
            )


def website(address: str) -> tuple[str, str] | None:
    """A place's website as ``(host, folder)``, the folder "" for a whole domain. None when it isn't the place's own."""
    host = host_of(address)
    if not host or is_never_host(host) or host in SITE_BUILDERS:
        return None
    text = address.strip()
    path = _FRONT_PAGE.sub("/", urlsplit(text if "//" in text else "//" + text).path.lower())
    if "." in path.rsplit("/", 1)[-1]:  # a page: its folder
        path = path.rsplit("/", 1)[0]
    path = path.rstrip("/") + "/"
    if path == "/":
        return None if host in SHARED_HOSTS else (host, "")
    return host, path


def read_places(path: Path) -> list[Place]:
    """The places to ask about.

    Left out: rows with no website of their own, and a site that takes in (or is) another place's.
    """
    with path.open(encoding="utf-8", newline="") as f:
        rows = [
            (row["jurisdiction_id"].strip(), website(row["website_host"] or ""))
            for row in csv.DictReader(f)
        ]
    sites = {(j, w[0] + (w[1] or "/")) for j, w in rows if j and w}
    places, seen, left_out = [], set(), 0
    for jurisdiction_id, site in rows:
        whole = site[0] + (site[1] or "/") if site else ""
        if (
            not jurisdiction_id
            or not site
            or any(other.startswith(whole) for j, other in sites if j != jurisdiction_id)
        ):
            left_out += 1
            logger.warning("leaving out {!r} ({}): no website of its own", jurisdiction_id, whole)
            continue
        if (jurisdiction_id, site) not in seen:
            seen.add((jurisdiction_id, site))
            places.append(Place(jurisdiction_id, *site))
    if left_out:
        logger.warning("left out {} of {} rows", left_out, len(rows))
    return places


def cdx_params(host: str, path: str = "") -> list[tuple[str, Any]]:
    return [
        ("url", host + path),
        ("matchType", "prefix" if path else "domain"),
        ("from", FROM_YEAR),
        ("filter", "statuscode:200"),
        ("filter", "urlkey:.*(agenda|minutes).*"),
        ("collapse", "urlkey"),
        ("fl", "original,timestamp,mimetype"),
        ("limit", LIMIT),
        ("output", "json"),
    ]


def capture_time(stamp: str) -> str:
    """``20260105120000`` to ``2026-01-05T12:00:00Z``; the stamp as given when it isn't 14 digits."""
    if not re.fullmatch(r"\d{14}", stamp):
        return stamp
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[8:10]}:{stamp[10:12]}:{stamp[12:]}Z"


def parse_cdx(body: str) -> list[Capture]:
    """The captures in a CDX ``output=json`` answer (a header row, then one row per address)."""
    if not body.strip():
        return []
    rows = json.loads(body)
    if not rows:
        return []
    header = rows[0]
    out = []
    for row in rows[1:]:
        item = dict(zip(header, row, strict=False))
        if item.get("original"):
            out.append(
                Capture(
                    item["original"],
                    capture_time(item.get("timestamp", "")),
                    item.get("mimetype", ""),
                )
            )
    return out


def _in_folder(url: str, host: str, path: str) -> bool:
    try:
        return host_of(url) == host and urlsplit(url).path.lower().startswith(path)
    except ValueError:
        return False


def lookup(wb: Wayback, host: str, path: str = "") -> list[Capture]:
    resp = wb.get(CDX_URL, cdx_params(host, path))
    resp.raise_for_status()
    captures = parse_cdx(resp.text)
    if path:  # checked here too: a neighbour's address must never be credited to this place
        captures = [c for c in captures if _in_folder(c.original_url, host, path)]
    return captures


def names_recent_year(url: str) -> bool:
    return bool(_RECENT_YEAR.search(unquote(url)))


def is_one_meetings_file(url: str, host: str) -> bool:
    return any(link.document_type for link in meeting_links(url, host))


def _summary(places: list[Place], tally: Counter, seconds: float, stopped: str | None) -> dict[str, Any]:
    asked = tally["read"] + tally["failed"]
    return {
        "places_in_list": len(places),
        "places_read": tally["read"],
        "places_failed": tally["failed"],
        "places_not_reached": len(places) - asked,
        "places_with_an_agenda_or_minutes_address": tally["any"],
        "places_with_a_pdf_or_word_file": tally["file"],
        "places_with_an_address_naming_2025_or_later": tally["recent"],
        "places_with_one_meetings_file": tally["meeting"],
        "addresses": tally["addresses"],
        "places_cut_off_at_500_addresses": tally["limit"],
        "seconds": round(seconds, 1),
        "seconds_per_place": round(seconds / asked, 1) if asked else None,
        "stopped": stopped,
    }


def run(
    places: list[Place],
    out: Path,
    wb: Wayback,
    max_minutes: float = 0,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Ask about each place, writing as it goes. 0 done or out of time, 3 refused, 4 too many failures."""
    out.mkdir(parents=True, exist_ok=True)
    tally: Counter = Counter()
    started = clock()
    stopped, code, failures = None, 0, 0
    with (
        (out / "documents.csv").open("x", encoding="utf-8", newline="") as fd,
        (out / "places.csv").open("x", encoding="utf-8", newline="") as fp,
    ):
        documents, log = csv.writer(fd), csv.writer(fp)
        documents.writerow(DOCUMENT_COLUMNS)
        log.writerow(PLACE_COLUMNS)
        for i, place in enumerate(places, 1):
            if max_minutes and clock() - started >= max_minutes * 60:
                stopped = f"out of time after {max_minutes:g} minutes"
                break
            asked = clock()
            try:
                captures = lookup(wb, place.host, place.path)
            except Blocked as exc:
                stopped, code = f"stopped at {place.host}: {exc}", 3
                break
            except (httpx.HTTPError, ValueError) as exc:
                note = f"{type(exc).__name__}: {exc}"[:200]
                log.writerow(
                    (place.jurisdiction_id, place.host, "failed", "", round(clock() - asked, 1), note)
                )
                tally["failed"] += 1
                failures += 1
                logger.warning("{}/{} {}: {}", i, len(places), place.host, note)
                if failures >= MAX_FAILURES_IN_A_ROW:
                    stopped, code = f"{failures} places in a row failed", 4
                    break
                continue
            failures = 0
            documents.writerows(
                (place.jurisdiction_id, c.original_url, c.capture_time, c.mime_type)
                for c in captures
            )
            seconds = round(clock() - asked, 1)
            note = f"only under {place.path}" if place.path else ""
            log.writerow((place.jurisdiction_id, place.host, "read", len(captures), seconds, note))
            tally["read"] += 1
            tally["addresses"] += len(captures)
            tally["any"] += bool(captures)
            tally["limit"] += len(captures) >= LIMIT
            tally["file"] += any(c.mime_type in DOCUMENT_TYPES for c in captures)
            tally["recent"] += any(names_recent_year(c.original_url) for c in captures)
            tally["meeting"] += any(
                is_one_meetings_file(c.original_url, place.host) for c in captures
            )
            fd.flush()
            fp.flush()
            logger.info(
                "{}/{} {}: {} addresses in {} s", i, len(places), place.host, len(captures), seconds
            )
    summary = _summary(places, tally, clock() - started, stopped)
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if stopped:
        logger.error("{}", stopped)
    logger.info("summary: {}", json.dumps(summary))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m ingestion.internet_archive.government_documents",
        description=__doc__.split("\n")[0],
    )
    parser.add_argument("--places", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="a folder with no earlier results")
    parser.add_argument("--limit", type=int, default=0, help="read at most N places (0 = all)")
    parser.add_argument("--start-at", type=int, default=0, help="skip the first N places (resume)")
    parser.add_argument("--delay", type=float, default=DELAY, help=f"at least {DELAY} seconds")
    parser.add_argument("--max-minutes", type=float, default=0, help="stop cleanly after this long")
    args = parser.parse_args(argv)
    if args.delay < DELAY:
        logger.error("--delay must be at least {} seconds", DELAY)
        return 2
    if (args.out / "documents.csv").exists():
        logger.error("{} already has results: give a new --out", args.out)
        return 2
    places = read_places(args.places)[args.start_at :]
    if args.limit:
        places = places[: args.limit]
    logger.info("Asking the Wayback Machine about {} places", len(places))
    with httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx.Timeout(180, connect=20),
        follow_redirects=True,
        transport=public_dns_transport(),
    ) as client:
        return run(places, args.out, StrictWayback(client, delay=args.delay), args.max_minutes)


if __name__ == "__main__":
    sys.exit(main())
