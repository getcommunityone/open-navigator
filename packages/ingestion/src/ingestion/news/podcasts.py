"""Pick civic podcast shows out of the weekly Podcast Index download (#1830).

Entirely local: reads the SQLite file read-only, makes no network request. Shows are classified by
deterministic patterns (no model) into ``government``, ``local_news`` or ``civic``; everything else is
dropped. Only the show's own author/owner field is read. Run::

    python -m ingestion.news.podcasts candidates [--db PATH] [--active-days 90] [--apply] [--dsn ...]

The default is a dry run; ``--apply`` upserts ``bronze.bronze_podcast_show``.
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path
from typing import Any

from loguru import logger

DEFAULT_DB = Path("data/cache/podcasts/podcastindex_feeds_2026-11-28.db")
TABLE = "bronze.bronze_podcast_show"
DESCRIPTION_CHARS = 1000
DAY = 86_400

# ---- Patterns (edit here) -------------------------------------------------------------------------------
# Public meeting platforms (AGENTS.md "Public meeting platforms"): a feed hosted there is the government's own.
MEETING_HOSTS = ("granicus.com", "legistar.com", "civicclerk.com", "civicplus.com", "iqm2.com", "swagit.com",
                 "civicweb.net", "escribemeetings.com", "primegov.com", "boarddocs.com", "municode.com",
                 "cablecast.tv", "novusagenda.com", "suiteonemedia.com", "townhallstreams.com")
GOVERNMENT_CATEGORIES = {"government"}
CIVIC_CATEGORIES = {"politics", "government", "local"}
NEWS_CATEGORIES = {"news"}
RELIGION_CATEGORIES = {"religion", "spirituality", "christianity", "religion & spirituality"}
RELIGION_TERMS = r"weather|forecast|church|ministr(?:y|ies)|sermon|pastor|bible|gospel|worship|\bfaith\b|\bmass\b"
GOVERNMENT_TERMS = (r"city council|town council|village council|county council|council meeting|common council|"
                    r"city commission|county commission|commissioners?|board of supervisors|selectboard|select board|"
                    r"village board|board of trustees|board of aldermen|planning commission|"
                    r"(?:city|town|village|borough|township|county) of \w|city and county of \w|"
                    r"school board|board of education")
NOT_A_PUBLISHER = (r"association|league of|\bleague\b|state of |department of|\bdept\b|\bagency\b|\bfederation\b|"
                   r"institute|foundation|university|\bcollege\b|\bpac\b|\bcaucus\b|\bparty\b|council on|council for")
STATION_CALL_LETTERS = r"\b[KW][A-Z]{2,3}(?:-(?:FM|AM|TV))?\b"
CIVIC_TERMS = (r"local politics|city hall|city council|council|zoning|school board|county commission|"
               r"league of cities|municipal|local government|public policy|civic")

_REL = re.compile(RELIGION_TERMS, re.IGNORECASE)
_GOV = re.compile(GOVERNMENT_TERMS, re.IGNORECASE)
_NOT_PUB = re.compile(NOT_A_PUBLISHER, re.IGNORECASE)
_CALLS = re.compile(STATION_CALL_LETTERS)
_NEWS_NAME = re.compile(r"gazette|herald|tribune|\btimes\b|public radio|\bnpr\b|courier|dispatch|"
                        r"\bpress\b|\bregister\b|\bpost\b|\bnews-?(?:leader|journal|press)\b", re.IGNORECASE)
_CIVIC = re.compile(CIVIC_TERMS, re.IGNORECASE)

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC",
}
STATE_CODES = set(STATES.values())
_CITY = r"(?:[A-Z][\w.'-]*)(?:\s+(?:[A-Z][\w.'-]*|of|de|la))*"
_CODE_PLACE = re.compile(rf"\b((?:(?:City|Town|Village|County|Borough) (?:and County )?of )?{_CITY}),\s*([A-Z]{{2}})\b")
_NAME_PLACE = re.compile(r"\b(" + "|".join(sorted(STATES, key=len, reverse=True)) + r")\b", re.IGNORECASE)

KIND_RANK = {"government": 1, "local_news": 2, "civic": 3}


@dataclass
class Show:
    podcast_show_id: str
    feed_url: str
    title: str
    author: str
    owner: str
    description: str
    language: str
    categories: list[str]
    host: str
    generator: str
    itunes_id: str | None
    podcast_guid: str
    episode_count: int | None
    newest_item: int
    show_kind: str
    place_text: str | None
    state_code: str | None
    source_file: str
    priority: int = 0

    @property
    def newest_episode_at(self) -> Any:
        from datetime import datetime

        return datetime.fromtimestamp(self.newest_item, tz=UTC)


def classify(title: str, author: str, description: str, categories: Sequence[str], host: str) -> str | None:
    """``government`` / ``local_news`` / ``civic``, or ``None`` to drop the show."""
    cats = {c.strip().lower() for c in categories if c and c.strip()}
    name = f"{title} {author}"
    if cats & RELIGION_CATEGORIES or _REL.search(name):
        return None
    host = (host or "").lower()
    on_platform = any(h in host for h in MEETING_HOSTS)
    names_government = bool(_GOV.search(name))
    publisher_ok = not _NOT_PUB.search(name)
    if on_platform and publisher_ok:
        return "government"
    if cats & GOVERNMENT_CATEGORIES and names_government:
        return "government" if publisher_ok else "civic"
    if cats & NEWS_CATEGORIES and (_CALLS.search(name) or _NEWS_NAME.search(name)):
        return "local_news"
    civic_words = _CIVIC.search(f"{name} {description[:300]}") or names_government
    if civic_words and (cats & (CIVIC_CATEGORIES | NEWS_CATEGORIES | {"society", "education"})):
        return "civic"
    return None


def find_place(title: str, author: str, description: str) -> tuple[str | None, str | None]:
    """``(place_text, state_code)`` from "City of X, ST", "X, ST" or a full state name; else ``(None, None)``."""
    for text in (title, author, description):
        for m in _CODE_PLACE.finditer(text or ""):
            if m.group(2) in STATE_CODES:
                return f"{m.group(1)}, {m.group(2)}", m.group(2)
    for text in (title, author, description):
        m = _NAME_PLACE.search(text or "")
        if m:
            return m.group(1), STATES[m.group(1).lower()]
    return None, None


def cutoff(active_days: int, now: float | None = None) -> int:
    return int((time.time() if now is None else now) - active_days * DAY)


def open_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)


SELECT_SQL = """
    SELECT id, url, title, itunesAuthor, itunesOwnerName, description, language, host, generator, itunesId,
           podcastGuid, episodeCount, newestItemPubdate,
           category1, category2, category3, category4, category5,
           category6, category7, category8, category9, category10
    FROM podcasts
    WHERE dead = 0 AND lower(language) LIKE 'en%' AND newestItemPubdate >= ?
      AND (duplicateOf IS NULL OR duplicateOf = '' OR duplicateOf = 0)
"""


def read_candidates(db: Path, active_days: int = 90, now: float | None = None) -> list[Show]:
    """Classified, prioritised shows (lower ``priority`` first; newest episode first within a kind)."""
    conn = open_readonly(db)
    shows: list[Show] = []
    try:
        for r in conn.execute(SELECT_SQL, (cutoff(active_days, now),)):
            cats = [str(c).strip().lower() for c in r[13:23] if c and str(c).strip()]
            title, author, owner, desc = r[2] or "", r[3] or "", r[4] or "", r[5] or ""
            kind = classify(title, f"{author} {owner}".strip(), desc, cats, f"{r[7] or ''} {r[1] or ''}")
            if kind is None:
                continue
            place, state = find_place(title, author or owner, desc)
            if kind != "government" and state is None:
                # A news or civic show counts as local only when it names a US place (#1830, owner review
                # 2026-12-04): call letters or "Times" alone let in national outlets and talk radio.
                continue
            shows.append(Show(str(r[0]), r[1] or "", title, author, owner, desc[:DESCRIPTION_CHARS], r[6] or "",
                              cats, r[7] or "", r[8] or "", str(r[9]) if r[9] else None, r[10] or "", r[11],
                              int(r[12]), kind, place, state, Path(db).name))
    finally:
        conn.close()
    shows.sort(key=lambda s: (KIND_RANK[s.show_kind], -s.newest_item))
    for i, s in enumerate(shows, 1):
        s.priority = KIND_RANK[s.show_kind] * 10_000_000 + i
    return shows


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        podcast_show_id   text PRIMARY KEY,
        feed_url          text,
        title             text,
        author            text,
        owner             text,
        description       text,
        language          text,
        categories        text[],
        host              text,
        generator         text,
        itunes_id         text,
        podcast_guid      text,
        episode_count     int,
        newest_episode_at timestamptz,
        show_kind         text NOT NULL,
        place_text        text,
        state_code        text,
        priority          int,
        source_file       text,
        loaded_at         timestamptz NOT NULL DEFAULT now()
    );
"""
COLUMNS = ("podcast_show_id", "feed_url", "title", "author", "owner", "description", "language", "categories",
           "host", "generator", "itunes_id", "podcast_guid", "episode_count", "newest_episode_at", "show_kind",
           "place_text", "state_code", "priority", "source_file")
UPSERT_SQL = (f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES %s ON CONFLICT (podcast_show_id) DO UPDATE SET "
              + ", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS[1:]) + ", loaded_at = now()")


def _dsn(explicit: str | None) -> str:
    if explicit and explicit.strip():
        return explicit.strip()
    from dotenv import load_dotenv

    load_dotenv()
    url = (os.environ.get("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    if url:
        return url
    from ingestion.data_centers.community_events import _dsn as fallback

    return fallback(None)


def apply(shows: Sequence[Show], dsn: str | None = None) -> int:
    from psycopg2.extras import execute_values

    from ingestion.news.store import connect

    conn = connect(_dsn(dsn))
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            rows = [(s.podcast_show_id, s.feed_url, s.title, s.author, s.owner, s.description, s.language,
                     s.categories, s.host, s.generator, s.itunes_id, s.podcast_guid, s.episode_count,
                     s.newest_episode_at, s.show_kind, s.place_text, s.state_code, s.priority, s.source_file)
                    for s in shows]
            for i in range(0, len(rows), 2000):
                execute_values(cur, UPSERT_SQL, rows[i:i + 2000])
        conn.commit()
    finally:
        conn.close()
    return len(shows)


def report(shows: Sequence[Show], examples: int = 15) -> str:
    out = [f"shows: {len(shows):,}", "per kind: " + ", ".join(f"{k}={v:,}" for k, v in
                                                              Counter(s.show_kind for s in shows).most_common())]
    out.append("top hosts: " + ", ".join(f"{h or '(none)'}={n:,}" for h, n in
                                         Counter(s.host for s in shows).most_common(10)))
    out.append("top states: " + ", ".join(f"{k}={n:,}" for k, n in
                                          Counter(s.state_code for s in shows if s.state_code).most_common(10)))
    for kind in KIND_RANK:
        out.append(f"-- {kind} examples")
        out += [f"   {s.title[:90]} [{s.state_code or '-'}] ({s.host or '-'})"
                for s in [x for x in shows if x.show_kind == kind][:examples]]
    return "\n".join(out)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("candidates", help="pick civic shows from the local download")
    c.add_argument("--db", type=Path, default=DEFAULT_DB)
    c.add_argument("--active-days", type=int, default=90)
    c.add_argument("--apply", action="store_true", help="write bronze.bronze_podcast_show (default: dry run)")
    c.add_argument("--dsn", default=None)
    args = ap.parse_args(argv)
    shows = read_candidates(args.db, args.active_days)
    print(report(shows))
    if args.apply:
        logger.success("Upserted {:,} shows into {}", apply(shows, args.dsn), TABLE)
    else:
        logger.info("Dry run: nothing written (use --apply)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
