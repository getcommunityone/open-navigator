"""Homelessness and housing conferences from CoC Alliance (#2181).

Reads https://cocalliance.org/conferences/ once and lands the schema.org ``Event`` JSON-LD objects raw in
``bronze.bronze_conference_cocalliance``. dbt does the rest (``stg_cocalliance__conference`` -> ``conference``).

Rules (AGENTS.md, scraping): public page only; robots.txt allows ``User-agent: *`` with
``Content-Signal: search=yes, ai-train=no, use=reference`` (we list and link, nothing is trained); the terms forbid
scraping only the CoC Finder dataset, not this list (checked 2026-12-06). One request per run, identified as
``open-navigator``; a 403/429 or any non-200 ends the run without retrying.

Usage::

    python -m ingestion.conferences.cocalliance [--dry-run] [--from-file page.html]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from typing import Any

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger
from sqlalchemy import text

SOURCE_URL = "https://cocalliance.org/conferences/"

TABLE = "bronze.bronze_conference_cocalliance"

DDL = f"""
create schema if not exists bronze;
create table if not exists {TABLE} (
    id               bigserial primary key,
    raw_event        jsonb not null,
    source_url       text not null,
    scraped_at       timestamptz not null default now(),
    scrape_batch_id  text not null
);
create index if not exists bronze_conference_cocalliance_batch_idx on {TABLE} (scrape_batch_id);
"""

_LD_JSON = re.compile(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)


def parse_events(html: str) -> list[dict[str, Any]]:
    """Every schema.org ``Event`` object in the page's JSON-LD blocks (arrays, single objects or ``@graph``)."""
    events: list[dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            kind = node.get("@type")
            kinds = kind if isinstance(kind, list) else [kind]
            if "Event" in kinds:
                events.append(node)
            elif "@graph" in node:
                walk(node["@graph"])

    for block in _LD_JSON.findall(html):
        try:
            walk(json.loads(block))
        except json.JSONDecodeError:
            logger.warning("Skipping a JSON-LD block that is not valid JSON")
    return events


def fetch(client: httpx.Client) -> str | None:
    """The page body, or None (logged) on any non-200. Never retried."""
    try:
        resp = client.get(SOURCE_URL)
    except httpx.HTTPError as err:
        logger.error("Could not reach {}: {}", SOURCE_URL, err)
        return None
    if resp.status_code != 200:
        logger.error("{} answered {}: stopping without retry", SOURCE_URL, resp.status_code)
        return None
    return resp.text


def load(events: list[dict[str, Any]], batch_id: str) -> int:
    from ingestion.pgutil import get_engine

    engine = get_engine()
    with engine.begin() as conn:
        for stmt in [s for s in DDL.split(";") if s.strip()]:
            conn.execute(text(stmt))
        for ev in events:
            conn.execute(
                text(
                    f"insert into {TABLE} (raw_event, source_url, scrape_batch_id) "
                    "values (cast(:raw as jsonb), :src, :batch)"
                ),
                {"raw": json.dumps(ev), "src": SOURCE_URL, "batch": batch_id},
            )
    return len(events)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="Parse and report; write nothing.")
    ap.add_argument("--from-file", help="Read a saved copy of the page instead of fetching (development).")
    args = ap.parse_args(argv)

    if args.from_file:
        html = open(args.from_file, encoding="utf-8").read()
    else:
        with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as client:
            html = fetch(client)
        if html is None:
            return 0  # skipped cleanly: the next night tries again
    events = parse_events(html)
    logger.info("{:,} events in the page's JSON-LD", len(events))
    if not events:
        logger.warning("No events found: the page layout may have changed. Nothing landed.")
        return 1
    if args.dry_run:
        for ev in events[:5]:
            logger.info("{} | {} | {}", ev.get("startDate"), ev.get("name"), (ev.get("location") or {}).get("name"))
        logger.success("Dry run: {:,} events parsed, nothing written", len(events))
        return 0
    n = load(events, uuid.uuid4().hex)
    logger.success("Landed {:,} events in {}", n, TABLE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
