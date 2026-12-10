"""Load data center hearing leads from the CC BY 4.0 trackers into bronze (#956).

    python -m ingestion.data_centers.load_hearing_tracker_leads              # every tracker
    python -m ingestion.data_centers.load_hearing_tracker_leads --tracker sitingradar
    python -m ingestion.data_centers.load_hearing_tracker_leads --dry-run    # fetch, don't write

Two trackers publish their meeting lists under CC BY 4.0 as a file meant to be downloaded
(see web_docs/docs/development/data-center-source-review.md):

* Data Center Fights, ``https://datacenterfights.com/data.json`` (its ``meetings`` list)
* Siting Radar, ``https://sitingradar.com/data/siting-radar-upcoming.csv``

A third, Data Centers Atlas, isn't CC BY: its publisher granted us its hearing list on 2026-12-09
(#2570, #2948): "the dates, governments, hearing bodies and links to the official notices", with
credit to Data Centers Atlas and a link to https://datacentersatlas.com/hearings/ wherever the
listings appear. Its page is HTML (``https://datacentersatlas.com/hearings/``), parsed here. Over
the VPN the site answers with a bot check, so that one page gets ONE plain request from the home
line (``scrapers.net.direct``, User-Agent open-navigator); if the bot check is still there the
tracker isn't loaded. Nothing ever solves a challenge (AGENTS.md, Scraping).

Each record is stored as given, one row per (tracker, record_id), in
``bronze.bronze_data_center_hearing_tracker_lead``. A tracker record is a LEAD, not a fact:
dbt (``stg_data_center_hearing_tracker_lead`` → ``int_data_center_hearing_lead``) turns it into a
lead, and a hearing is shown only after the government's own page confirms it
(``fetch_hearing_sources`` then ``data_center_hearing``). The trackers' text is never served.

Politeness: one request per tracker per run, through ``community_events.PoliteFetcher``
(descriptive User-Agent, robots.txt, the never-fetch list). Run it at most daily.

Writes only to the local / dev warehouse: ``--database-url``, else ``NEON_DATABASE_URL_DEV``.
It never falls back to the production database.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin

import httpx
import psycopg2
from loguru import logger
from psycopg2.extras import Json

from ingestion.data_centers.community_events import (
    USER_AGENT,
    PoliteFetcher,
    looks_like_bot_challenge,
)
from ingestion.meetings.adapters import STATE_CODES


@dataclass(frozen=True)
class Tracker:
    key: str
    feed_url: str
    attribution: str
    # One plain home-line request when the VPN gets a bot check (owner rule, 2026-12-08).
    home_line_on_bot_check: bool = False


TRACKERS: dict[str, Tracker] = {
    "datacenterfights": Tracker(
        "datacenterfights",
        "https://datacenterfights.com/data.json",
        "Data Center Fights (datacenterfights.com), CC BY 4.0",
    ),
    "sitingradar": Tracker(
        "sitingradar",
        "https://sitingradar.com/data/siting-radar-upcoming.csv",
        "Siting Radar (sitingradar.com/pending), CC BY 4.0",
    ),
    "datacentersatlas": Tracker(
        "datacentersatlas",
        "https://datacentersatlas.com/hearings/",
        "Data Centers Atlas (datacentersatlas.com/hearings), used with permission",
        home_line_on_bot_check=True,
    ),
}

TABLE = "bronze.bronze_data_center_hearing_tracker_lead"
DDL = f"""
    CREATE TABLE IF NOT EXISTS {TABLE} (
        tracker      text NOT NULL,
        record_id    text NOT NULL,
        feed_url     text NOT NULL,
        attribution  text NOT NULL,
        fetched_at   timestamptz NOT NULL,
        record       jsonb NOT NULL,
        PRIMARY KEY (tracker, record_id)
    )
"""
UPSERT = f"""
    INSERT INTO {TABLE} (tracker, record_id, feed_url, attribution, fetched_at, record)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (tracker, record_id) DO UPDATE SET
        feed_url = EXCLUDED.feed_url, attribution = EXCLUDED.attribution,
        fetched_at = EXCLUDED.fetched_at, record = EXCLUDED.record
"""


def parse_datacenterfights(body: bytes) -> list[tuple[str, dict[str, Any]]]:
    """``(record_id, record)`` for each entry of the ``meetings`` list of data.json."""
    meetings = json.loads(body).get("meetings") or []
    return [(str(m["id"]), m) for m in meetings if isinstance(m, dict) and m.get("id")]


def parse_sitingradar(body: bytes) -> list[tuple[str, dict[str, Any]]]:
    """``(record_id, record)`` for each CSV row, keyed by its ``item_id``."""
    text = body.decode("utf-8-sig", errors="replace")
    return [
        (row["item_id"], dict(row))
        for row in csv.DictReader(io.StringIO(text))
        if row.get("item_id")
    ]


_ATLAS_ITEM = re.compile(
    r'<li class="hr-item"(?: id="(?P<id>[^"]*)")?>(?P<body>.*?)</li>', re.DOTALL
)


def _atlas_field(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text, re.DOTALL)
    if not m:
        return None
    value = re.sub(r"<[^>]+>", "", m.group(1))
    value = re.sub(r"\s+", " ", html.unescape(value)).strip()
    return value or None


def parse_datacentersatlas(body: bytes) -> list[tuple[str, dict[str, Any]]]:
    """``(record_id, record)`` for each listing on the Data Centers Atlas hearings page.

    Keeps the fields the publisher granted (date, government, hearing body as named in the
    title, link to the official notice) plus the listing's kind and where-line, verbatim.
    ``place`` and ``state`` split the where-line before its ``·``: "Limerick Township, Montgomery
    County, Pennsylvania" -> place "Limerick Township", state "Pennsylvania", state_code "PA".
    A listing with no id (the recent-decisions list) is keyed by a hash of its date and link.
    """
    text = body.decode("utf-8", errors="replace")
    rows: list[tuple[str, dict[str, Any]]] = []
    for m in _ATLAS_ITEM.finditer(text):
        item = m.group("body")
        date = (
            re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"', item) or [None, None]
        )[1]
        name = re.search(
            r'<a class="hr-name" href="([^"]*)"[^>]*>(.*?)</a>', item, re.DOTALL
        )
        srcs = re.findall(r'<a class="src" href="([^"]+)"', item)
        where = _atlas_field(r'<p class="hr-where">(.*?)</p>', item)
        parts = [p.strip() for p in (where or "").split("·")[0].split(",") if p.strip()]
        state = parts[-1] if parts and parts[-1] in STATE_CODES else None
        place = parts[0] if state and len(parts) >= 2 else None
        atlas_url = (
            urljoin(TRACKERS["datacentersatlas"].feed_url, html.unescape(name.group(1)))
            if name
            else None
        )
        source_url = html.unescape(srcs[0]) if srcs else None
        if not date or not (source_url or atlas_url):
            continue
        record_id = (
            m.group("id")
            or "h-"
            + hashlib.sha1(
                f"{date}|{source_url or atlas_url}|{name.group(2) if name else ''}".encode()
            ).hexdigest()[:16]
        )
        rows.append(
            (
                record_id,
                {
                    "date": date,
                    "kind": _atlas_field(r'<span class="hr-kind">(.*?)</span>', item),
                    "title": _atlas_field(r'<a class="hr-name"[^>]*>(.*?)</a>', item),
                    "where": where,
                    "place": place,
                    "state": state,
                    "state_code": STATE_CODES.get(state) if state else None,
                    "source_url": source_url,
                    "atlas_url": atlas_url,
                },
            )
        )
    return rows


PARSERS = {
    "datacenterfights": parse_datacenterfights,
    "sitingradar": parse_sitingradar,
    "datacentersatlas": parse_datacentersatlas,
}


def home_line_get(url: str) -> httpx.Response:
    """One plain GET from the home line (off the VPN), identified as open-navigator."""
    from scrapers.net.direct import direct_interface, direct_transport

    iface = direct_interface()
    if not iface:
        raise RuntimeError("no home-line interface for the bot-check retry")
    with httpx.Client(
        transport=direct_transport(iface),
        timeout=60.0,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        return client.get(url)


def _is_bot_check(resp: httpx.Response) -> bool:
    ctype = resp.headers.get("content-type", "")
    return resp.status_code in (403, 503) or (
        "html" in ctype and looks_like_bot_challenge(resp.text)
    )


def fetch_tracker(
    fetcher: PoliteFetcher,
    tracker: Tracker,
    home_get: Callable[[str], httpx.Response] = home_line_get,
) -> list[tuple[str, dict[str, Any]]]:
    """Fetch and parse one tracker's file. Raises on a refused or failed fetch.

    A tracker marked ``home_line_on_bot_check`` whose page (or robots.txt) is a bot check over
    the VPN gets one home-line request; a bot check there too raises.
    """
    try:
        resp = fetcher.get(
            tracker.feed_url
        )  # PermissionError when robots.txt / never-fetch says no
    except PermissionError:
        if not tracker.home_line_on_bot_check:
            raise
        resp = None
    if tracker.home_line_on_bot_check and (resp is None or _is_bot_check(resp)):
        logger.info(
            "{}: bot check over the VPN; one request from the home line", tracker.key
        )
        resp = home_get(tracker.feed_url)
        if _is_bot_check(resp):
            raise RuntimeError("bot check from the home line too; not loaded")
    if resp.status_code >= 400:
        raise RuntimeError(f"HTTP {resp.status_code}")
    return PARSERS[tracker.key](resp.content)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--tracker",
        action="append",
        choices=sorted(TRACKERS),
        help="Only this tracker.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Fetch and report, but don't write."
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("NEON_DATABASE_URL_DEV"),
        help="Local / dev warehouse (default NEON_DATABASE_URL_DEV). Never production.",
    )
    args = parser.parse_args(argv)
    if not args.dry_run and not args.database_url:
        logger.error(
            "Set NEON_DATABASE_URL_DEV or pass --database-url (the local / dev warehouse)"
        )
        return 2

    fetcher = PoliteFetcher(min_interval=3.0)
    fetched_at = datetime.now(UTC)
    loaded: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    failed = 0
    for key in args.tracker or sorted(TRACKERS):
        tracker = TRACKERS[key]
        try:
            loaded[key] = fetch_tracker(fetcher, tracker)
        except Exception as err:  # noqa: BLE001 - one tracker failing must not stop the other
            failed += 1
            logger.error("{}: not loaded: {}: {}", key, type(err).__name__, err)
            continue
        logger.info("{}: {:,} record(s)", key, len(loaded[key]))

    if args.dry_run:
        logger.info("dry run: nothing written")
        return 1 if failed else 0
    with psycopg2.connect(args.database_url) as conn, conn.cursor() as cur:
        cur.execute(DDL)
        for key, records in loaded.items():
            tracker = TRACKERS[key]
            for record_id, record in records:
                cur.execute(
                    UPSERT,
                    (
                        key,
                        record_id,
                        tracker.feed_url,
                        tracker.attribution,
                        fetched_at,
                        Json(record),
                    ),
                )
        conn.commit()
    total = sum(len(r) for r in loaded.values())
    logger.success(
        "Stored {:,} tracker record(s) in {} ({} tracker(s) failed)",
        total,
        TABLE,
        failed,
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
