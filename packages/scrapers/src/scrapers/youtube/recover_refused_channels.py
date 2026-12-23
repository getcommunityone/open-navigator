"""Re-check the right-name channels the search gate refused, from answers already paid for.

Reads VidNavigator's saved search answers, never a new search, for places with no channel. A candidate refused only for
want of a state is judged from its own page (:mod:`scrapers.youtube.channel_page_proof`). Biggest places first. A dry
run by default; ``--apply`` loads the accepted channels into the local warehouse.

CLI::

    python -m scrapers.youtube.recover_refused_channels --min-population 10000 --limit 50
    python -m scrapers.youtube.recover_refused_channels --min-population 10000 --apply
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any

import psycopg2
import requests
from core_lib.paths import repo_root
from loguru import logger

from scrapers.youtube import load_missing_county_channels as discover
from scrapers.youtube.channel_page_proof import (
    METHOD,
    ChannelPage,
    NameIndex,
    PageRefused,
    judge,
    read_channel_page,
)
from scrapers.youtube.vidnavigator_search import (
    VidNavigatorSearch,
    channels_from_videos,
    meeting_query,
)
from scrapers.youtube.vpn_guard import exit_if_vpn_off, require_vpn

NEEDS_PROOF = "nothing_ties_it_to_the_state_or_website"
PAUSE_S = 1.0
PAGES_KEPT_S = 7 * 86_400
MAX_UNREAD_IN_A_ROW = 5
_PLACES_SQL = """
    SELECT p.jurisdiction_id, p.name, p.state_code, p.jurisdiction_type, COALESCE(p.population, 0),
           COALESCE(p.website_url, '')
    FROM public.jurisdictions p
    WHERE COALESCE(p.is_government, false)
      AND p.jurisdiction_type IN ('city', 'town', 'county')
      AND COALESCE(p.population, 0) >= %(min_pop)s
      AND (%(states)s::text[] IS NULL OR p.state_code = ANY(%(states)s))
      AND NOT EXISTS (SELECT 1 FROM intermediate.int_events_channels c WHERE c.jurisdiction_id = p.jurisdiction_id)
    ORDER BY p.population DESC NULLS LAST, p.jurisdiction_id
"""
_TYPE = {"county": "county", "city": "municipality", "town": "township"}


def refused_for_proof(
    videos: list[dict[str, Any]], *, name: str, jurisdiction_type: str, state_code: str, website_url: str
) -> list[dict[str, Any]]:
    """The saved answer's channels the gate refused only because nothing showed the state."""
    refused: list[dict[str, Any]] = []
    for channel in channels_from_videos(videos):
        rejection = discover._searched_channel_rejection(
            channel, jurisdiction_name=name, jurisdiction_type=jurisdiction_type, state_code=state_code,
            website_url=website_url,
        )
        if rejection is not None and rejection[1] == NEEDS_PROOF:
            refused.append(channel)
    return refused


class PageStore:
    """Channel pages read in the last week, so a second run (or ``--apply`` after a dry run) reads none of them again."""

    def __init__(self, path: Path, *, now: float | None = None) -> None:
        self._path = path
        self._pages: dict[str, ChannelPage] = {}
        cutoff = (now if now is not None else time.time()) - PAGES_KEPT_S
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["read_at"] >= cutoff:
                    self._pages[row["channel_id"]] = ChannelPage(**row["page"])

    def get(self, channel_id: str) -> ChannelPage | None:
        return self._pages.get(channel_id)

    def add(self, channel_id: str, page: ChannelPage) -> None:
        self._pages[channel_id] = page
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"channel_id": channel_id, "read_at": time.time(), "page": asdict(page)}) + "\n")


@exit_if_vpn_off
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--states", default="", help="comma-separated state codes (default: all)")
    p.add_argument("--min-population", type=int, default=10_000)
    p.add_argument("--limit", type=int, default=0, help="most channel pages to read (default: no limit)")
    p.add_argument("--apply", action="store_true", help="load accepted channels into the local warehouse")
    p.add_argument("--report", type=Path, help="write every decision here as JSON lines")
    p.add_argument("--database-url", default="")
    args = p.parse_args(argv)

    require_vpn()
    db_url = discover.resolve_database_url(args.database_url)
    states = [s.strip().upper() for s in args.states.split(",") if s.strip()] or None
    with psycopg2.connect(db_url) as conn, conn.cursor() as cur:
        cur.execute(_PLACES_SQL, {"min_pop": args.min_population, "states": states})
        places = cur.fetchall()
        index = NameIndex.load(conn)
    saved = VidNavigatorSearch.from_env()
    session = requests.Session()
    outcome: Counter[str] = Counter()
    accepted: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    taken: set[str] = set()
    decisions: list[dict[str, Any]] = []
    pages = unread = 0
    store = PageStore(saved.cache_dir.parent / "youtube_channel_pages.jsonl")
    try:
        for jid, name, state, kind, population, website in places:
            videos = saved._cached(meeting_query(name, state, is_county=kind == "county"), 20)
            if videos is None:
                continue
            for channel in refused_for_proof(
                videos, name=name, jurisdiction_type=_TYPE[kind], state_code=state, website_url=website
            ):
                if args.limit and pages >= args.limit:
                    raise StopIteration
                title, cid = str(channel["channel_title"]), str(channel["channel_id"])
                page = store.get(cid)
                if page is None:
                    page = read_channel_page(cid, session)
                    pages += 1
                    time.sleep(PAUSE_S)
                    if page is None:
                        unread += 1
                        if unread >= MAX_UNREAD_IN_A_ROW:
                            raise PageRefused(f"{unread} pages in a row came back incomplete")
                    else:
                        unread = 0
                        store.add(cid, page)
                    if pages % 50 == 0:
                        logger.info("{} page(s) read so far, {} accepted", pages, len(taken))
                if page is None:
                    ok, why = False, "page_not_read"
                else:
                    ok, why = judge(
                        page, name=name, state_code=state, website_url=website,
                        exact_title=discover._only_names_government(title, name, state)
                        or discover._run_together_name(title, "", name, _TYPE[kind]),
                        only_state=index.only_state(name, state, is_county=kind == "county"),
                        shared_in_state=index.shared_in_state(name, state, kind, title),
                    )
                if ok and cid in taken:
                    ok, why = False, "already_given_to_another_place"
                outcome[why] += 1
                decisions.append(
                    {"jurisdiction_id": jid, "population": population, "title": title, "channel_id": cid, "ok": ok,
                     "why": why, "newest_days": page.newest_days if page else None, "links": page.links[:4] if page else []}
                )
                if ok:
                    taken.add(cid)
                    accepted[(state, _TYPE[kind])].append(
                        {"jurisdiction_id": jid, "county_name": name, "jurisdiction_type": _TYPE[kind],
                         "website_url": website, "channel_id": cid, "channel_url": channel["channel_url"],
                         "channel_title": title, "discovery_method": METHOD, "candidate_count": 1,
                         "source_priority": "fallback_discovery"}
                    )
                    break
    except StopIteration:
        logger.info("Stopped at --limit {}", args.limit)
    except PageRefused as exc:
        logger.error("YouTube refused a page ({}); stopping", exc)
    found = sum(len(v) for v in accepted.values())
    logger.info("{} channel page(s) read, {} accepted: {}", pages, found, dict(outcome.most_common()))
    if args.report:
        args.report.write_text("".join(json.dumps(d) + "\n" for d in decisions), encoding="utf-8")
    if not args.apply:
        logger.info("Dry run: nothing saved. --apply loads the accepted channels.")
        return 0
    out_dir = repo_root() / "data" / "cache" / "batch_jobs"
    out_dir.mkdir(parents=True, exist_ok=True)
    failed = 0
    for (state, jtype), rows in sorted(accepted.items()):
        path = out_dir / f"recovered_channels_{state}_{jtype}.csv"
        discover.write_csv(path, rows)
        if discover.load_candidates_for_state(path, state, python=sys.executable, jurisdiction_type=jtype) != 0:
            failed += 1
            logger.error("Loading {} {} channel(s) for {} failed; the list is kept at {}", len(rows), jtype, state, path)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
