"""Survey where the governments around each US data center publish their meetings (#460).

For every US site in ``public.data_center_site`` this finds the town (from the
address) and the county, reads each government's website, and records every
meeting platform the site links to (YouTube, Granicus, Swagit, Legistar, CivicPlus
Agenda Center, ...), with the URL, the media it carries and the page it was on.

robots.txt is honoured on every non-government host (``robots_disallowed``), a government's own host
keeps only its Crawl-delay, and each host gets one request at a time, at least 2 s apart (#3048).
Bot protection is respected, never worked around. A 403 or a challenge page over the VPN
gets one retry from the home line per host (owner rule 2026-12-08, AGENTS.md; #3561), as
``scrapers.state_directories.crawl`` does: a host that answers there is read from the home
line for the rest of the run, and a 403, 429 or challenge there too is recorded as ``blocked``
and left alone. A 429 is never retried from another address, guessed vendor probes are never
retried, and Google and YouTube hosts never use the home line. Ordinary connection failures
(DNS, timeouts, resets) get the VPN-aware retry in :mod:`scrapers.discovery.scrape_http`. A real browser is used only for pages
that loaded fine but build their links with JavaScript. For governments whose site
could not be read, the survey still checks what is public elsewhere: meeting
portals on the vendors' own hosts (``<slug>.legistar.com``, ``<slug>.iqm2.com``,
...) and, with ``--youtube-search N``, a capped YouTube Data API channel search.
Both only count a hit when the page or channel names the government and its state.

Usage::

    python -m scrapers.discovery.survey_meeting_sources --data-center-sites            # dry run
    python -m scrapers.discovery.survey_meeting_sources --data-center-sites --apply --youtube-search 40
    python -m scrapers.discovery.survey_meeting_sources --jurisdiction-id abilene_4801000

The same pages' links to officials, staff directories, boards, local legislation and municipal
code are classified by rules in code (:mod:`scrapers.discovery.page_links`, no model) and saved
in ``bronze.bronze_jurisdiction_page_link`` (#3051), in the same transaction.

``--links-only`` (#5588) reads just the home page of each government whose site answered last time, largest places first,
and renews only its permits, business license, trash and short-term rental links. Meeting sources and every other kind of
link stay as they are. A site that refuses us (403, 429, bot check, robots.txt) keeps none of those four::

    python -m scrapers.discovery.survey_meeting_sources --links-only --types municipality,county,township --batch 200 --apply

``--apply`` creates ``bronze.bronze_jurisdiction_meeting_source`` and replaces the
rows of each government surveyed in the run (others are left alone). A
government with nothing found gets one row with ``platform='none'`` (and its
website as ``url``, or ``''``), so its website status is still on record. Every
run also writes a JSON and a CSV report to ``data/cache/data_center_survey/``.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
import time
from typing import Any, Awaitable, Callable, Iterable, Optional, Protocol, Sequence, TypeVar
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger

from scrapers.discovery.meeting_source_fingerprints import (
    VIDEO_PLATFORMS,
    MeetingSource,
    challenge_reason,
    classify_url,
    detect_meeting_sources,
    link_count,
    meeting_page_links,
    merge_sources,
)
from scrapers.discovery.page_links import KINDS as LINK_KINDS
from scrapers.discovery.page_links import SERVICE_KINDS, PageLink, extract_page_links, select_links
from scrapers.discovery.scrape_http import (
    home_line_available,
    is_scrape_transport_or_vpn_failure,
    make_scrape_async_client,
)
from scrapers.net.direct import is_excluded_host
from scrapers.platforms.http import parse_robots, robots_allows, robots_crawl_delay
from scrapers.state_directories.crawl import is_government_host

TABLE = "bronze.bronze_jurisdiction_meeting_source"
LINK_TABLE = "bronze.bronze_jurisdiction_page_link"


def link_kind_check() -> str:
    """The CHECK clause on ``bronze_jurisdiction_page_link.kind``, from ``page_links.KINDS``."""
    return "CHECK (kind IN (" + ", ".join(f"'{k}'" for k in LINK_KINDS) + "))"


NONE_PLATFORM = "none"
# Platforms the pipeline already reads (so "readers to build" leaves them out).
PLATFORMS_ALREADY_READ = frozenset({
    "youtube", "legistar", "suiteone", "granicus",
    "civicclerk", "civicplus_agenda_center", "escribe", "swagit", "civicweb",
    "iqm2", "primegov", "novusagenda", "cablecast", "municode_meetings",
    "vimeo", "powerdms",
})

MAX_HTML_BYTES = 3_000_000
# The robots.txt product token we are known by, and the least time between two requests to one host (#3048).
ROBOTS_AGENT = "open-navigator"
MIN_HOST_INTERVAL_S = 2.0
# Vendor-host probes are guesses (most slugs don't exist), so they get a short timeout and
# no direct-egress retry: a dead guess costs seconds, not 40 s (#3048).
PROBE_TIMEOUT_S = 6.0
# Governments surveyed at once. Pacing is per host, so different hosts run in parallel (#3048).
DEFAULT_CONCURRENCY = 32
MAX_CONNECTIONS = 64
_T = TypeVar("_T")
YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"

STATE_NAMES: dict[str, str] = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
_STATE_BY_NAME = {name.lower(): code for code, name in STATE_NAMES.items()}

# Census place-name suffixes and the LSAD code for census-designated places.
_PLACE_SUFFIXES = (
    "charter township", "township", "city", "town", "village", "borough", "cdp",
    "municipality", "plantation", "consolidated government", "unified government",
)
CDP_LSAD = "57"
_WORD_EXPANSIONS = {"st": "saint", "ste": "sainte", "mt": "mount", "ft": "fort"}


def repo_root() -> Path:
    """The checkout this module lives in (the folder holding ``packages/`` and ``pyproject.toml``)."""
    try:
        from core_lib.paths import repo_root as core_repo_root  # added by #459

        return Path(core_repo_root())
    except ImportError:
        pass
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "packages").is_dir() and (parent / "pyproject.toml").is_file():
            return parent
    return Path.cwd()


# --------------------------------------------------------------------------------
# Address parsing and place matching
# --------------------------------------------------------------------------------


@dataclass(frozen=True)
class ParsedAddress:
    place_text: str
    state_code: str
    zip_code: Optional[str]
    has_street: bool  # the place segment still carries a street (no comma before the city)


_TAIL_RE = re.compile(r"(?:,\s*|\s+)([A-Za-z]{2})(?:\s+(\d{5})(?:-\d{4})?)?\s*$")


def parse_address(address: Optional[str]) -> Optional[ParsedAddress]:
    """Split ``"..., City, ST 12345"`` into the city text, state and ZIP.

    Handles a trailing ``, USA``, full state names (``Ridgeland, Mississippi``) and a
    missing comma before the city (``5800 EDGEWOOD RD SW CEDAR RAPIDS, IA``), in
    which case ``place_text`` keeps the street words and ``has_street`` is True.
    """
    if not address:
        return None
    s = " ".join(address.replace("\n", " ").split())
    s = re.sub(r",?\s*(USA|U\.S\.A\.|United States)\.?$", "", s, flags=re.I).strip(" ,")
    state_code: Optional[str] = None
    zip_code: Optional[str] = None
    before = ""
    m = _TAIL_RE.search(s)
    if m and m.group(1).upper() in STATE_NAMES:
        state_code, zip_code = m.group(1).upper(), m.group(2)
        before = s[: m.start()]
    else:
        low = s.lower()
        tail_zip = re.search(r"\s+(\d{5})(?:-\d{4})?$", s)
        core = s[: tail_zip.start()] if tail_zip else s
        low = core.lower()
        for name in sorted(_STATE_BY_NAME, key=len, reverse=True):
            if low.endswith(name):
                state_code = _STATE_BY_NAME[name]
                zip_code = tail_zip.group(1) if tail_zip else None
                before = core[: len(core) - len(name)]
                break
    if not state_code:
        return None
    before = before.strip(" ,")
    if not before:
        return None
    segments = [seg.strip() for seg in before.split(",") if seg.strip()]
    place = segments[-1]
    has_street = len(segments) == 1 and bool(re.search(r"\d", place))
    return ParsedAddress(place_text=place, state_code=state_code, zip_code=zip_code, has_street=has_street)


def normalize_place_name(name: str) -> str:
    """Lowercase, expand St/Mt/Ft, drop punctuation and Census suffixes like ``city`` or ``village``."""
    s = name.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    words = [_WORD_EXPANSIONS.get(w, w) for w in s.split()]
    s = " ".join(words)
    changed = True
    while changed:
        changed = False
        for suffix in _PLACE_SUFFIXES:
            if s.endswith(" " + suffix):
                s = s[: -len(suffix) - 1].strip()
                changed = True
    for prefix in ("city of ", "town of ", "village of ", "borough of "):
        if s.startswith(prefix):
            s = s[len(prefix):]
    return s


def match_place(parsed: ParsedAddress, places: Sequence[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """The municipality in ``places`` (one state's rows) that ``parsed.place_text`` names.

    Exact name first. When the segment still carries the street (no comma before the
    city), try its trailing words, longest first. Incorporated places win over
    census-designated places with the same name.
    """
    index: dict[str, list[dict[str, Any]]] = {}
    for row in places:
        key = normalize_place_name(str(row.get("name") or ""))
        if key:
            index.setdefault(key, []).append(row)

    def pick(key: str) -> Optional[dict[str, Any]]:
        rows = index.get(key)
        if not rows:
            return None
        return sorted(rows, key=lambda r: (str(r.get("lsad") or "") == CDP_LSAD, str(r.get("geoid") or "")))[0]

    text = normalize_place_name(parsed.place_text)
    hit = pick(text)
    if hit or not parsed.has_street:
        return hit
    words = text.split()
    for start in range(1, len(words)):
        cand = " ".join(words[start:])
        if re.search(r"\d", cand):
            continue
        hit = pick(cand)
        if hit:
            return hit
    return None


# --------------------------------------------------------------------------------
# Warehouse access
# --------------------------------------------------------------------------------


class Warehouse(Protocol):
    def data_center_sites(self) -> list[dict[str, Any]]: ...
    def places(self, state_code: str) -> list[dict[str, Any]]: ...
    def county_for_place(self, geoid: str) -> Optional[dict[str, Any]]: ...
    def county_for_zip(self, zip_code: str) -> Optional[dict[str, Any]]: ...
    def jurisdiction(self, jurisdiction_id: str) -> Optional[dict[str, Any]]: ...
    def websites(self, jurisdiction_id: str) -> list[dict[str, Any]]: ...
    def governments_with_websites(
        self, types: Sequence[str], states: Sequence[str], resurvey: bool, limit: int = 0, retry_failed: bool = False,
        reread_none_before: Optional[str] = None, links_only: bool = False, skip: int = 0, retry_blocked: bool = False,
    ) -> list[dict[str, Any]]: ...


def warehouse_dsn() -> str:
    """Local warehouse DSN (``SURVEY_DATABASE_URL`` overrides). Never a Neon URL by default."""
    for var in ("SURVEY_DATABASE_URL", "OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV"):
        explicit = (os.getenv(var) or "").strip()
        if explicit:
            return explicit
    raise RuntimeError(
        "No database URL configured: set SURVEY_DATABASE_URL, "
        "OPEN_NAVIGATOR_DATABASE_URL, or NEON_DATABASE_URL_DEV."
    )


_JURISDICTION_COLS = "jurisdiction_id, geoid, name, jurisdiction_type, state_code, state, lsad"


# The survey's own home-line retry for a refusal shipped on 2026-12-14 (#3561): a site blocked before this day never had it.
HOME_LINE_RETRY_SINCE = "2026-12-15"
SELECTABLE_TYPES = ("municipality", "county", "school_district", "township")


def selection_sql(
    types: Sequence[str], states: Sequence[str], resurvey: bool, limit: int = 0, table_exists: bool = True,
    retry_failed: bool = False, reread_none_before: Optional[str] = None, links_only: bool = False, skip: int = 0,
    retry_blocked: bool = False,
) -> tuple[str, list[Any]]:
    """SQL + params for every government of ``types`` (in ``states``, if given) that has a website.

    Websites come from ``intermediate.int_jurisdiction_websites`` (the table ``websites()`` reads).
    Governments that already have a row in ``TABLE`` are skipped unless ``resurvey``; a survey that
    found nothing writes a ``none`` row, so it counts as surveyed. ``table_exists`` False (first run)
    drops the skip clause. ``reread_none_before`` (a date) selects instead the governments whose
    site answered before that date and gave no meeting source (#4371). ``links_only`` selects the governments whose
    site answered last time, largest population first, and ``skip`` leaves out the first ones of that order (#5588).
    ``retry_blocked`` selects only the governments blocked before the home-line retry existed (#5779): asked once more,
    a site that still refuses carries a newer date and is not selected again.
    """
    unknown = sorted(set(types) - set(SELECTABLE_TYPES))
    if not types or unknown:
        raise ValueError(f"--types must be some of {', '.join(SELECTABLE_TYPES)}; got {list(types)}")
    where = ["j.jurisdiction_type = ANY(%s)"]
    params: list[Any] = [list(types)]
    if states:
        where.append("j.state_code = ANY(%s)")
        params.append([x.upper() for x in states])
    where.append(
        "EXISTS (SELECT 1 FROM intermediate.int_jurisdiction_websites w "
        "WHERE w.jurisdiction_id = j.jurisdiction_id AND w.website_url IS NOT NULL)"
    )
    if links_only:
        if table_exists:
            where.append(f"EXISTS (SELECT 1 FROM {TABLE} m WHERE m.jurisdiction_id = j.jurisdiction_id "
                         "AND m.website_status = 'ok')")
    elif reread_none_before and table_exists:
        where.append(
            f"EXISTS (SELECT 1 FROM {TABLE} m WHERE m.jurisdiction_id = j.jurisdiction_id "
            f"AND m.platform = '{NONE_PLATFORM}' AND m.website_status = 'ok' AND m.surveyed_at < %s::date)"
        )
        params.append(reread_none_before)
    elif retry_blocked and table_exists:
        where.append(
            f"EXISTS (SELECT 1 FROM {TABLE} m WHERE m.jurisdiction_id = j.jurisdiction_id "
            "AND m.website_status = 'blocked' AND m.surveyed_at < %s::date)"
        )
        params.append(HOME_LINE_RETRY_SINCE)
    elif not resurvey and table_exists:
        # --retry-failed: a site that timed out or had no address last time is read again.
        # A blocked site (403, 429, bot check) is not: that means stop (AGENTS.md, Scraping).
        # Neither is one whose robots.txt disallows us (a non-government host, #3048).
        failed = " AND COALESCE(m.website_status, '') NOT IN ('unreachable', 'missing')" if retry_failed else ""
        where.append(f"NOT EXISTS (SELECT 1 FROM {TABLE} m WHERE m.jurisdiction_id = j.jurisdiction_id{failed})")
    order = "j.state_code, j.jurisdiction_id"
    if links_only:
        order = ("(SELECT max(p.population) FROM public.jurisdictions p WHERE p.jurisdiction_id = j.jurisdiction_id) "
                 "DESC NULLS LAST, j.jurisdiction_id")
    sql = (
        f"SELECT {', '.join('j.' + c.strip() for c in _JURISDICTION_COLS.split(','))} "
        f"FROM intermediate.int_jurisdictions j WHERE {' AND '.join(where)} ORDER BY {order}"
    )
    if limit and limit > 0:
        sql += " LIMIT %s"
        params.append(int(limit))
    if links_only and skip > 0:
        sql += " OFFSET %s"
        params.append(int(skip))
    return sql, params


class PgWarehouse:
    """Reads the local warehouse with psycopg2."""

    def __init__(self, dsn: Optional[str] = None) -> None:
        import psycopg2
        import psycopg2.extras

        self._conn = psycopg2.connect(dsn or warehouse_dsn())
        self._conn.autocommit = True
        self._cursor_factory = psycopg2.extras.RealDictCursor
        self._places: dict[str, list[dict[str, Any]]] = {}

    def _all(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        with self._conn.cursor(cursor_factory=self._cursor_factory) as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

    def _one(self, sql: str, params: Sequence[Any] = ()) -> Optional[dict[str, Any]]:
        rows = self._all(sql, params)
        return rows[0] if rows else None

    def data_center_sites(self) -> list[dict[str, Any]]:
        return self._all(
            "SELECT data_center_site_id, site_name, address, state_code, state "
            # Epoch AI sites only: registry sites (#958) have no street address to find the town from; widening is #979.
            "FROM public.data_center_site WHERE state_code IS NOT NULL AND source = 'epoch' "
            "ORDER BY data_center_site_id"
        )

    def places(self, state_code: str) -> list[dict[str, Any]]:
        if state_code not in self._places:
            self._places[state_code] = self._all(
                f"SELECT {_JURISDICTION_COLS} FROM intermediate.int_jurisdictions "
                "WHERE state_code = %s AND jurisdiction_type = 'municipality'",
                (state_code,),
            )
        return self._places[state_code]

    def _county(self, county_fips: str) -> Optional[dict[str, Any]]:
        return self._one(
            f"SELECT {_JURISDICTION_COLS} FROM intermediate.int_jurisdictions "
            "WHERE jurisdiction_type = 'county' AND geoid = %s",
            (county_fips,),
        )

    def county_for_place(self, geoid: str) -> Optional[dict[str, Any]]:
        row = self._one(
            "SELECT county_fips FROM public.jurisdiction_county_crosswalk WHERE geoid = %s LIMIT 1", (geoid,)
        )
        return self._county(row["county_fips"]) if row and row.get("county_fips") else None

    def county_for_zip(self, zip_code: str) -> Optional[dict[str, Any]]:
        row = self._one(
            "SELECT county, bus_ratio FROM bronze.bronze_jurisdictions_zip_county "
            "WHERE zip = %s ORDER BY bus_ratio DESC NULLS LAST, tot_ratio DESC NULLS LAST LIMIT 1",
            (zip_code,),
        )
        if not row or row.get("bus_ratio") is None or float(row["bus_ratio"]) < 0.5:
            return None
        return self._county(str(row["county"]).strip())

    def jurisdiction(self, jurisdiction_id: str) -> Optional[dict[str, Any]]:
        return self._one(
            f"SELECT {_JURISDICTION_COLS} FROM intermediate.int_jurisdictions WHERE jurisdiction_id = %s LIMIT 1",
            (jurisdiction_id,),
        )

    def governments_with_websites(
        self, types: Sequence[str], states: Sequence[str], resurvey: bool, limit: int = 0, retry_failed: bool = False,
        reread_none_before: Optional[str] = None, links_only: bool = False, skip: int = 0, retry_blocked: bool = False,
    ) -> list[dict[str, Any]]:
        row = self._one("SELECT to_regclass(%s) AS t", (TABLE,))
        sql, params = selection_sql(
            types, states, resurvey, limit, table_exists=bool(row and row.get("t")), retry_failed=retry_failed,
            reread_none_before=reread_none_before, links_only=links_only, skip=skip, retry_blocked=retry_blocked,
        )
        return self._all(sql, params)

    def websites(self, jurisdiction_id: str) -> list[dict[str, Any]]:
        rows = self._all(
            "SELECT website_url, domain_name, website_source, agency FROM intermediate.int_jurisdiction_websites "
            "WHERE jurisdiction_id = %s AND website_url IS NOT NULL",
            (jurisdiction_id,),
        )
        for table in (
            "bronze.bronze_jurisdictions_municipalities_scraped",
            "bronze.bronze_jurisdictions_counties_scraped",
        ):
            rows += self._all(
                f"SELECT COALESCE(NULLIF(homepage_final_url, ''), homepage_url) AS website_url, "
                f"NULL AS domain_name, 'scraped' AS website_source, NULL AS agency FROM {table} "
                "WHERE jurisdiction_id = %s AND COALESCE(NULLIF(homepage_final_url, ''), homepage_url) IS NOT NULL",
                (jurisdiction_id,),
            )
        return rows

    def write_service_links(self, jurisdiction_ids: Sequence[str], link_rows: Sequence[dict[str, Any]]) -> int:
        """Renew only the service links (``page_links.SERVICE_KINDS``) of these governments (#5588).

        Their links of every other kind are read back and written again unchanged, with their own dates, and their
        meeting sources are not touched.
        """
        ids = sorted(set(jurisdiction_ids))
        kept = self._all(
            f"SELECT jurisdiction_id, jurisdiction_type, state_code, kind, url, link_text, found_on, surveyed_at "
            f"FROM {LINK_TABLE} WHERE jurisdiction_id = ANY(%s) AND kind <> ALL(%s)",
            (ids, list(SERVICE_KINDS)),
        )
        self.write_rows([], [*kept, *link_rows], links_of=ids)
        return len(link_rows)

    def write_rows(self, rows: Sequence[dict[str, Any]], link_rows: Sequence[dict[str, Any]] = (),
                   links_of: Sequence[str] = ()) -> int:
        """Create the bronze tables if needed and write ``rows`` and ``link_rows``.

        A run is a snapshot of each government it surveyed: that government's earlier
        rows are replaced (so a source that is gone, or a wrong one, doesn't linger),
        then the new rows are upserted, all in one transaction. Governments not in this
        run keep their rows. The page links (#3051) are replaced the same way, in the same
        transaction, for every government in ``rows`` and in ``links_of``.
        """
        import psycopg2.extras

        self._conn.autocommit = False
        try:
            written = self._write_rows(rows, psycopg2.extras, link_rows, links_of)
            self._conn.commit()
            return written
        except Exception:
            self._conn.rollback()
            raise
        finally:
            self._conn.autocommit = True

    def _write_rows(self, rows: Sequence[dict[str, Any]], extras: Any, link_rows: Sequence[dict[str, Any]] = (),
                    links_of: Sequence[str] = ()) -> int:
        with self._conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS bronze")
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {TABLE} (
                    jurisdiction_id     text        NOT NULL,
                    geoid               text,
                    state_code          text,
                    jurisdiction_type   text,
                    platform            text        NOT NULL,
                    url                 text        NOT NULL,
                    media               text,
                    found_on            text,
                    website_status      text,
                    website_reason      text        NULL,
                    website_http_status integer     NULL,
                    data_center_site_id text        NULL,
                    surveyed_at         timestamptz NOT NULL DEFAULT now(),
                    CONSTRAINT bronze_jurisdiction_meeting_source_pkey PRIMARY KEY (jurisdiction_id, platform, url),
                    CONSTRAINT bronze_jurisdiction_meeting_source_media_chk
                        CHECK (media IS NULL OR media IN ('video', 'documents', 'both'))
                )
                """
            )
            # Tables made before #638 lack the block reason and HTTP status.
            cur.execute(
                f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS website_reason text, "
                "ADD COLUMN IF NOT EXISTS website_http_status integer"
            )
            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {LINK_TABLE} (
                    jurisdiction_id   text        NOT NULL,
                    jurisdiction_type text,
                    state_code        text,
                    kind              text        NOT NULL,
                    url               text        NOT NULL,
                    link_text         text,
                    found_on          text,
                    surveyed_at       timestamptz NOT NULL DEFAULT now(),
                    CONSTRAINT bronze_jurisdiction_page_link_pkey PRIMARY KEY (jurisdiction_id, kind, url)
                )
                """
            )
            # The kind check follows page_links.KINDS, so a table made before a new kind (#2278) is widened in place.
            cur.execute(f"ALTER TABLE {LINK_TABLE} DROP CONSTRAINT IF EXISTS bronze_jurisdiction_page_link_kind_chk")
            cur.execute(f"ALTER TABLE {LINK_TABLE} ADD CONSTRAINT bronze_jurisdiction_page_link_kind_chk {link_kind_check()}")
            if not rows and not link_rows and not links_of:
                return 0
            cols = [
                "jurisdiction_id", "geoid", "state_code", "jurisdiction_type", "platform", "url", "media",
                "found_on", "website_status", "website_reason", "website_http_status",
                "data_center_site_id", "surveyed_at",
            ]
            surveyed = sorted({r["jurisdiction_id"] for r in rows})
            # A portal a vendor sweep found stays (found_on '<vendor>_sweep': Municode Meetings #4433, CivicClerk and
            # eScribe #4448): the survey can't confirm one from the page, which often doesn't name the place, so a
            # re-survey would otherwise drop it.
            cur.execute(
                f"DELETE FROM {TABLE} WHERE jurisdiction_id = ANY(%s) AND (found_on IS NULL OR right(found_on, 6) <> '_sweep')",
                (surveyed,),
            )
            if rows:
                extras.execute_values(
                    cur,
                    f"INSERT INTO {TABLE} ({', '.join(cols)}) VALUES %s "
                    "ON CONFLICT (jurisdiction_id, platform, url) DO UPDATE SET "
                    + ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c not in ("jurisdiction_id", "platform", "url")),
                    [tuple(r[c] for c in cols) for r in rows],
                )
            # A government's earlier links go, even when this survey found none.
            linked = sorted(set(surveyed) | set(links_of) | {r["jurisdiction_id"] for r in link_rows})
            cur.execute(f"DELETE FROM {LINK_TABLE} WHERE jurisdiction_id = ANY(%s)", (linked,))
            if link_rows:
                lcols = ["jurisdiction_id", "jurisdiction_type", "state_code", "kind", "url", "link_text",
                         "found_on", "surveyed_at"]
                extras.execute_values(
                    cur,
                    f"INSERT INTO {LINK_TABLE} ({', '.join(lcols)}) VALUES %s "
                    "ON CONFLICT (jurisdiction_id, kind, url) DO UPDATE SET "
                    + ", ".join(f"{c} = EXCLUDED.{c}" for c in lcols if c not in ("jurisdiction_id", "kind", "url")),
                    [tuple(r[c] for c in lcols) for r in link_rows],
                )
        return len(rows)

    def record_history(self, results: Sequence["GovernmentResult"]) -> None:
        """Date what the survey found in ``bronze_jurisdiction_meeting_source_history`` (#1824).

        The current table above is still rewritten as before. A government whose own site
        could not be read (blocked, robots_disallowed, unreachable, missing) and gave no source is left alone.
        """
        from scrapers.discovery.meeting_source_history import FoundSource, MeetingSourceHistory

        hist = MeetingSourceHistory(self._conn)
        hist.ensure_table()
        for r in results:
            if not r.sources and r.website_status != "ok":
                logger.info("{}: own site {}; history left as is", r.government.jurisdiction_id, r.website_status)
                continue
            found = [FoundSource(s.platform, s.url, s.found_on) for s in r.sources]
            hist.record_survey(r.government.jurisdiction_id, found)

    def close(self) -> None:
        self._conn.close()


# --------------------------------------------------------------------------------
# Governments around the sites
# --------------------------------------------------------------------------------


@dataclass
class Government:
    jurisdiction_id: str
    geoid: Optional[str]
    name: str
    state_code: str
    state: str
    jurisdiction_type: str
    site_ids: list[str] = field(default_factory=list)


@dataclass
class SiteMatch:
    data_center_site_id: str
    site_name: Optional[str]
    address: Optional[str]
    state_code: str
    city_text: Optional[str]
    city_jurisdiction_id: Optional[str]
    city_status: str  # matched | cdp | unmatched | unparsed
    county_jurisdiction_id: Optional[str]
    county_match: str  # crosswalk | zip | same_as_city | unmatched


def _government(row: dict[str, Any]) -> Government:
    return Government(
        jurisdiction_id=str(row["jurisdiction_id"]),
        geoid=row.get("geoid"),
        name=str(row.get("name") or ""),
        state_code=str(row.get("state_code") or ""),
        state=str(row.get("state") or STATE_NAMES.get(str(row.get("state_code") or ""), "")),
        jurisdiction_type=str(row.get("jurisdiction_type") or ""),
    )


def resolve_site_governments(
    sites: Iterable[dict[str, Any]], wh: Warehouse
) -> tuple[list[Government], list[SiteMatch]]:
    """The city and county governments around each site, de-duplicated, plus one match record per site.

    A census-designated place has no municipal government, so only its county is
    surveyed. When the city can't be matched, the county comes from the address ZIP
    (HUD ZIP-county crosswalk, the county holding most of the ZIP's business addresses).
    """
    governments: dict[str, Government] = {}
    matches: list[SiteMatch] = []

    def add(row: dict[str, Any], site_id: str) -> str:
        gov = governments.setdefault(str(row["jurisdiction_id"]), _government(row))
        if site_id not in gov.site_ids:
            gov.site_ids.append(site_id)
        return gov.jurisdiction_id

    for site in sites:
        site_id = str(site["data_center_site_id"])
        state_code = str(site.get("state_code") or "").upper()
        parsed = parse_address(site.get("address"))
        if parsed and parsed.state_code != state_code:
            parsed = ParsedAddress(parsed.place_text, state_code, parsed.zip_code, parsed.has_street)
        city_id: Optional[str] = None
        county_id: Optional[str] = None
        county_match = "unmatched"
        city_status = "unparsed" if parsed is None else "unmatched"
        place = match_place(parsed, wh.places(state_code)) if parsed else None
        if place:
            city_status = "cdp" if str(place.get("lsad") or "") == CDP_LSAD else "matched"
            if city_status == "matched":
                city_id = add(place, site_id)
            county = wh.county_for_place(str(place["geoid"])) if place.get("geoid") else None
            if county and normalize_place_name(str(county.get("name") or "")) == normalize_place_name(str(place.get("name") or "")):
                county_match = "same_as_city"  # independent city (Virginia): one government, already listed
            elif county:
                county_id, county_match = add(county, site_id), "crosswalk"
        if county_id is None and county_match == "unmatched" and parsed and parsed.zip_code:
            county = wh.county_for_zip(parsed.zip_code)
            if county and str(county.get("state_code") or "") == state_code:
                county_id, county_match = add(county, site_id), "zip"
        matches.append(
            SiteMatch(
                data_center_site_id=site_id,
                site_name=site.get("site_name"),
                address=site.get("address"),
                state_code=state_code,
                city_text=parsed.place_text if parsed else None,
                city_jurisdiction_id=city_id,
                city_status=city_status,
                county_jurisdiction_id=county_id,
                county_match=county_match,
            )
        )
    return list(governments.values()), matches


_SOURCE_RANK = {"override": 0, "gsa": 1, "naco": 2, "uscm": 3, "league": 4, "scraped": 5, "wikidata": 6}
# Hosts of a department or side project rather than the government's main site.
_SIDE_SITE_RE = re.compile(
    r"(sheriff|911|court|attorney|probate|health|workforce|jobs|police|library|election|vote|"
    r"conversations|ready|tourism|visit|chamber|pd[a-z]{0,2}\.)",
    re.I,
)


def name_tokens(gov: Government) -> list[str]:
    """Strings a government's own domain usually contains (``racine``, ``sanantonio``, ``mtpleasant``)."""
    words = re.sub(r"[^a-z0-9 ]", "", _core_name(gov).lower()).split()
    if not words:
        return []
    tokens = {"".join(words)}
    short = {"mount": "mt", "saint": "st", "fort": "ft", "st": "saint", "mt": "mount", "ft": "fort"}
    if words[0] in short:
        tokens.add(short[words[0]] + "".join(words[1:]))
    return sorted(tokens)


def rank_websites(rows: Iterable[dict[str, Any]], gov: Government, limit: int = 3) -> list[str]:
    """Candidate homepages for ``gov``, best first.

    Order: curated overrides, hosts that carry the government's name, ``.gov``, source,
    shorter domains. Dropped: department side-sites (sheriff, 911, courts ...), GSA rows
    registered by a different agency, and (for non-counties) Wikidata or scraped rows
    whose host doesn't carry the name.

    Counties (#474): after the #461 FIPS/state Wikidata match, do **not** drop
    Wikidata/scraped county URLs just because the host lacks the full county name
    (abbreviated domains like ``tuscco.com`` for Tuscaloosa County are real). Ranking
    still prefers named hosts, ``.gov``, and curated sources (NACO/override) first.
    """
    tokens = name_tokens(gov)
    core = _core_name(gov).lower()
    require_named_host = gov.jurisdiction_type != "county"
    best: dict[str, tuple[tuple[int, int, int, int, int], str]] = {}
    for row in rows:
        url = str(row.get("website_url") or "").strip()
        if not url:
            continue
        if not url.lower().startswith(("http://", "https://")):
            url = "https://" + url
        host = (urlsplit(url).hostname or "").lower()
        if not host or "." not in host or _SIDE_SITE_RE.search(host):
            continue
        bare = host[4:] if host.startswith("www.") else host
        source = str(row.get("website_source") or "")
        named = any(t in bare.replace("-", "") for t in tokens)
        agency = str(row.get("agency") or "").lower()
        if source == "gsa" and agency and core not in agency:
            continue
        if require_named_host and source in ("wikidata", "scraped") and not named:
            continue
        key = (
            0 if source == "override" else 1,
            0 if named else 1,
            0 if bare.endswith(".gov") else 1,
            _SOURCE_RANK.get(source, 9),
            len(bare),
        )
        if bare not in best or key < best[bare][0]:
            best[bare] = (key, url)
    return [url for _, url in sorted(best.values())][:limit]


# --------------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------------


def _html_of(resp: httpx.Response) -> str:
    """The response body when it is HTML (or untyped), capped at ``MAX_HTML_BYTES``; else ""."""
    ctype = resp.headers.get("content-type", "").lower()
    return resp.text[:MAX_HTML_BYTES] if ("html" in ctype or not ctype) else ""


@dataclass
class Page:
    url: str
    final_url: str
    status_code: int
    html: str
    outcome: str  # ok | blocked | robots_disallowed | unreachable
    reason: Optional[str] = None


class Fetcher:
    """Polite page fetcher: robots.txt, one request at a time per host, no bot-block evasion (#3048).

    - A non-government host's robots.txt is read first (as ``open-navigator``); a disallowed URL is
      not fetched and comes back as ``robots_disallowed``. A government's own host (``.gov``, ``.mil``,
      state or local ``.us``) skips the Disallow check (AGENTS.md, #2736) but its Crawl-delay is honoured.
      A public meeting vendor that admits only search engines is read by the ``PoliteClient`` rule.
      A robots.txt that cannot be fetched at all is not a disallow, but nothing is read from a
      non-government host this time (``unreachable``, ``robots_unreachable``).
    - Requests to one host are serialised, across every government in the run, at least
      ``MIN_HOST_INTERVAL_S`` apart (or the host's Crawl-delay when longer).
    """

    def __init__(
        self,
        concurrency: int = DEFAULT_CONCURRENCY,
        timeout_s: float = 20.0,
        use_browser: bool = True,
        *,
        client: Optional[httpx.AsyncClient] = None,
        min_interval_s: float = MIN_HOST_INTERVAL_S,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._sem = asyncio.Semaphore(concurrency)
        self._timeout = timeout_s
        self._use_browser = use_browser
        self._client = client or make_scrape_async_client(
            timeout=timeout_s,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
            limits=httpx.Limits(max_connections=MAX_CONNECTIONS, max_keepalive_connections=MAX_CONNECTIONS // 2),
        )
        self._min_interval = min_interval_s
        self._clock = clock
        self._sleep = sleep
        self._host_locks: dict[str, asyncio.Lock] = {}
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, Optional[RobotFileParser]] = {}  # None: robots.txt unreachable
        self._robots_locks: dict[str, asyncio.Lock] = {}
        self._crawl_delay: dict[str, float] = {}
        self._pw: Any = None
        self._browser: Any = None
        self._browser_lock = asyncio.Lock()
        self._browser_sem = asyncio.Semaphore(2)
        self._browser_broken = False
        # The one home-line retry for a 403 or a challenge page (#3561): hosts tried, and hosts that answered there.
        self._home_line_tried: set[str] = set()
        self._home_line_hosts: set[str] = set()

    async def _direct_get(self, url: str) -> httpx.Response:
        """One GET outside the VPN (the home line), as open-navigator."""
        async with make_scrape_async_client(
            timeout=self._timeout, headers={"User-Agent": USER_AGENT}, direct_egress=True
        ) as direct:
            return await direct.get(url)

    async def _get(self, url: str, probe: bool = False) -> httpx.Response:
        if not probe and (urlsplit(url).hostname or "").lower() in self._home_line_hosts:
            try:
                return await self._direct_get(url)
            except Exception as exc:  # noqa: BLE001 - the home line dropped; the normal route decides
                logger.debug("home line failed for {} ({!r}); trying the normal route", url, exc)
        try:
            if probe:
                return await self._client.get(url, timeout=PROBE_TIMEOUT_S)
            return await self._client.get(url)
        except Exception as exc:
            if probe or not is_scrape_transport_or_vpn_failure(exc=exc):
                raise
            # Ordinary connection failure: one retry outside the VPN/proxy. Never for an HTTP status.
            return await self._direct_get(url)

    async def _home_line_retry(self, url: str, why: str) -> httpx.Response | None:
        """The one home-line retry for a 403 or a challenge page over the VPN (owner rule 2026-12-08; #3561).

        Once per host, never for a Google or YouTube host, and only when the home line is a different route. It waits
        the host's gap first, so the host still sees one request at a time, slowly. Returns None when not tried or when
        the request fails; a 403, 429 or challenge there is returned as is, and the caller records ``blocked``.
        """
        host = (urlsplit(url).hostname or "").lower()
        if host in self._home_line_tried or is_excluded_host(url) or not home_line_available():
            return None
        self._home_line_tried.add(host)
        await self._sleep(max(self._min_interval, self._crawl_delay.get(host, 0.0)))
        try:
            retry = await self._direct_get(url)
        except Exception as exc:  # noqa: BLE001 - keep the VPN answer
            logger.info("{}: {} over the VPN; the home line failed too ({!r})", host, why, exc)
            return None
        if challenge_reason(_html_of(retry), retry.status_code):
            logger.warning("{}: {} over the VPN and blocked from the home line too; stopping (AGENTS.md)", host, why)
        else:
            self._home_line_hosts.add(host)
            logger.info("{}: {} over the VPN, {} from the home line; using it for this host", host, why, retry.status_code)
        return retry

    async def _paced(self, host: str, call: Callable[[], Awaitable[_T]]) -> _T:
        """Run ``call`` as the only request to ``host``, after the host's minimum gap."""
        async with self._host_locks.setdefault(host, asyncio.Lock()):
            gap = max(self._min_interval, self._crawl_delay.get(host, 0.0))
            last = self._last_request.get(host)
            if last is not None:
                wait = gap - (self._clock() - last)
                if wait > 0:
                    await self._sleep(wait)
            try:
                return await call()
            finally:
                self._last_request[host] = self._clock()

    async def _robots_for(self, url: str, probe: bool = False) -> Optional[RobotFileParser]:
        """The host's parsed robots.txt, read once (paced). None when it could not be fetched."""
        parts = urlsplit(url)
        origin = f"{parts.scheme or 'https'}://{(parts.netloc or '').lower()}"
        host = (parts.hostname or "").lower()
        async with self._robots_locks.setdefault(origin, asyncio.Lock()):
            if origin not in self._robots:
                robots_url = f"{origin}/robots.txt"
                try:
                    resp = await self._paced(host, lambda: self._get(robots_url, probe))
                except Exception as exc:  # noqa: BLE001 - robots.txt that cannot be read tells us nothing
                    logger.info("robots.txt unreachable at {} ({!r}); not treated as a disallow", origin, exc)
                    self._robots[origin] = None
                else:
                    parser = parse_robots(robots_url, resp.status_code, resp.text)
                    self._robots[origin] = parser
                    self._crawl_delay[host] = robots_crawl_delay(parser, ROBOTS_AGENT)
            return self._robots[origin]

    async def fetch(self, url: str, probe: bool = False) -> Page:
        """One page. ``probe``: a guessed vendor URL, fetched with a short timeout and no retry."""
        host = (urlsplit(url).hostname or "").lower()
        parser = await self._robots_for(url, probe)
        if not is_government_host(host):
            if parser is None:
                return Page(url, url, 0, "", "unreachable", "robots_unreachable")
            if not robots_allows(parser, url, ROBOTS_AGENT):
                return Page(url, url, 0, "", "robots_disallowed", "robots_txt_disallows")
        # Wait for the host first, then for a concurrency slot, so a queue on one host
        # does not use up the slots other governments need. The render below is a second
        # request to the same host, so it stays inside the pacing.
        return await self._paced(host, lambda: self._fetch_paced(url, probe))

    async def _fetch_paced(self, url: str, probe: bool = False) -> Page:
        async with self._sem:
            return await self._fetch_one(url, probe)

    async def _fetch_one(self, url: str, probe: bool = False) -> Page:
        try:
            resp = await self._get(url, probe)
        except Exception as exc:  # noqa: BLE001 - every failure is an outcome to record
            return Page(url, url, 0, "", "unreachable", f"{type(exc).__name__}: {exc}"[:200])
        html = _html_of(resp)
        reason = challenge_reason(html, resp.status_code)
        if reason and reason != "http_429" and not probe:
            # 429 means slow down, never try from another address; a guessed vendor URL gets no retry.
            retry = await self._home_line_retry(url, reason)
            if retry is not None:
                resp, html = retry, _html_of(retry)
                reason = challenge_reason(html, resp.status_code)
        final_url = str(resp.url)
        if reason:
            return Page(url, final_url, resp.status_code, "", "blocked", reason)
        if resp.status_code >= 400:
            return Page(url, final_url, resp.status_code, "", "unreachable", f"http_{resp.status_code}")
        page = Page(url, final_url, resp.status_code, html, "ok")
        if self._use_browser and html and "<script" in html.lower() and link_count(html) < 8:
            rendered = await self._render(final_url)
            if rendered and not challenge_reason(rendered, 200) and link_count(rendered) > link_count(html):
                page.html = rendered
                page.reason = "rendered_with_browser"
        return page

    async def _render(self, url: str) -> Optional[str]:
        """Render a page whose links are built by JavaScript. Not used for blocked pages."""
        if self._browser_broken:
            return None
        async with self._browser_lock:
            if self._browser is None:
                try:
                    from playwright.async_api import async_playwright

                    self._pw = await async_playwright().start()
                    self._browser = await self._pw.chromium.launch(headless=True)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("Browser unavailable, JavaScript-built links will be missed: {}", exc)
                    self._browser_broken = True
                    return None
        async with self._browser_sem:
            context = await self._browser.new_context(user_agent=USER_AGENT)
            try:
                page = await context.new_page()
                await page.goto(url, wait_until="domcontentloaded", timeout=int(self._timeout * 1000))
                try:
                    await page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:  # noqa: BLE001 - pages that never go idle still have their DOM
                    pass
                return (await page.content())[:MAX_HTML_BYTES]
            except Exception as exc:  # noqa: BLE001
                logger.debug("browser render failed url={} detail={}", url, exc)
                return None
            finally:
                await context.close()

    async def close(self) -> None:
        await self._client.aclose()
        if self._browser is not None:
            await self._browser.close()
        if self._pw is not None:
            await self._pw.stop()


# --------------------------------------------------------------------------------
# Name checks (vendor pages and YouTube channels)
# --------------------------------------------------------------------------------

_GOV_WORDS = "city|town|village|borough|township"
_NOT_GOVERNMENT_WORDS = re.compile(
    r"\b(school|schools|isd|usd|district|chamber|news|church|library|police|sheriff|fire|tourism|visit|"
    r"university|college|historical|museum|realtor|real estate|fan|fans|radio|tv news)\b",
    re.I,
)
# Same list without the school words: a school district's own channel is named with them (#3046).
_NOT_SCHOOL_DISTRICT_WORDS = re.compile(
    r"\b(chamber|news|church|library|police|sheriff|fire|tourism|visit|"
    r"university|college|historical|museum|realtor|real estate|fan|fans|radio|tv news)\b",
    re.I,
)
_SCHOOL_SUFFIX = re.compile(
    r"\s+(school district|schools district|public schools|schools|school|isd|usd|"
    r"independent school district|unified school district|board of education)$",
    re.I,
)
_SCHOOL_QUALIFIERS = re.compile(
    r"\s+(city|county|independent|consolidated|community|unified|public|area|regional|local|special|municipal)$",
    re.I,
)
# After a district's name: "Schools", "Public Schools", "School District", "Board of Education", "ISD".
# City and county are left out on purpose: "Marshall County Schools" is not "Marshall City Schools" (#3046).
_SCHOOL_WORDS = (
    r"(?:(?:public|independent|consolidated|community|unified|area|regional|local) )*"
    r"(?:schools?|school district|isd|usd|board of education)"
)
# Trailing district numbers and codes: "District 625", "#1", "No. 3", "R-1", "49-5", "C-2".
_SCHOOL_NUMBER = re.compile(r"(?:\s+(?:no\.?|number|#)?\s*#?[a-z]?-?\d[\w-]*)+$", re.I)
_SCHOOL_UNIT = re.compile(r"\s+(?:community unit|unit)$", re.I)


def _plain(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9#]+", " ", text.lower()).split())


def _core_name(gov: Government) -> str:
    name = gov.name.strip()
    if gov.jurisdiction_type == "school_district":
        name = _SCHOOL_NUMBER.sub("", name).strip()
        prev = None
        while prev != name:
            prev = name
            name = _SCHOOL_UNIT.sub("", _SCHOOL_SUFFIX.sub("", name)).strip()
        return name
    if gov.jurisdiction_type == "county":
        name = re.sub(r"\s+(county|parish|borough|census area|municipality)$", "", name, flags=re.I)
    return name


def names_government(text: str, gov: Government) -> bool:
    """``text`` names this government the way an official page or channel would.

    Municipality: "City of X", "Town of X", "X City" ... County: "X County" / "X Parish".
    """
    core = re.escape(" ".join(_core_name(gov).lower().split()))
    low = " ".join(text.lower().split())
    if gov.jurisdiction_type == "school_district":
        return _names_school_district(text, gov)
    if gov.jurisdiction_type == "county":
        return bool(re.search(rf"\b{core} (county|parish)\b(?!\s+(school|schools|board of education))", low))
    not_school = r"(?!\s+(school|schools|isd|unified|public schools|board of education))"
    return bool(
        re.search(rf"\b({_GOV_WORDS}) of {core}\b{not_school}", low)
        or re.search(rf"\b{core},? ({_GOV_WORDS})\b{not_school}", low)
    )


def _names_school_district(text: str, gov: Government) -> bool:
    """"Albertville City Schools", "Marshall County School District", "Board of Education of Marshall County".

    The district's own full name always counts ("Independent School District 625"). A name
    that carries a qualifier ("Albertville City") also matches its bare place name, but only
    as "Albertville Schools" / "Albertville School District" / "Albertville Board of
    Education", never followed by another qualifier, so a city district never takes the
    county district's page or channel, or the other way round (#3046).
    """
    plain = _plain(text)
    full = _plain(gov.name)
    if full and re.search(rf"(?<![a-z0-9]){re.escape(full)}(?![a-z0-9])", plain):
        return True
    core_name = _core_name(gov)
    core = re.escape(_plain(core_name))
    if not core:
        return False
    if re.search(rf"\b{core} {_SCHOOL_WORDS}\b", plain) or re.search(
        rf"\b(?:school district|schools|board of education) of {core}\b", plain
    ):
        return True
    bare = re.escape(_plain(_SCHOOL_QUALIFIERS.sub("", core_name)))
    return bool(bare and bare != core and re.search(rf"\b{bare} (?:schools|school district|board of education)\b", plain))


def names_state(text: str, gov: Government) -> bool:
    if gov.state and gov.state.lower() in text.lower():
        return True
    st = re.escape(gov.state_code)
    return bool(re.search(rf",\s*{st}\b|\b{st}\s+\d{{5}}\b|\s{st}\s*$", text))


# --------------------------------------------------------------------------------
# Off-site checks: vendor URL patterns and YouTube search
# --------------------------------------------------------------------------------


def vendor_slugs(gov: Government) -> list[str]:
    base = re.sub(r"[^a-z0-9]", "", _core_name(gov).lower())
    st = gov.state_code.lower()
    if not base:
        return []
    if gov.jurisdiction_type == "county":
        return [f"{base}county{st}", f"{base}county", f"{base}co{st}"]
    return [f"{base}{st}", base, f"cityof{base}"]


def vendor_probe_urls(gov: Government) -> list[str]:
    """Portal URLs on the vendors' own hosts where this government's meetings would be."""
    st = gov.state_code.lower()
    urls: list[str] = []
    for slug in vendor_slugs(gov):
        urls += [
            f"https://{slug}.legistar.com/Calendar.aspx",
            f"https://{slug}.granicus.com/ViewPublisher.php?view_id=1",
            f"https://{slug}.iqm2.com/Citizens/Default.aspx",
            f"https://{slug}.primegov.com/public/portal",
            f"https://pub-{slug}.escribemeetings.com/",
            f"https://{slug}.suiteonemedia.com/",
            f"https://{slug}.new.swagit.com/views/",
        ]
    base = re.sub(r"[^a-z0-9]", "", _core_name(gov).lower())
    if base:
        urls.append(f"https://{base}-{st}.municodemeetings.com/")
    return urls


def vendor_host_label(url_or_host: str) -> str:
    """First label of a vendor host (``madison-al`` from ``https://madison-al.municodemeetings.com/``)."""
    raw = (url_or_host or "").strip()
    if not raw:
        return ""
    host = urlsplit(raw if "://" in raw else f"https://{raw}").hostname or raw
    return host.split(".")[0].lower()


def vendor_host_state_code(url_or_host: str) -> Optional[str]:
    """Two-letter state encoded in a vendor host, if the host carries one.

    Only the hyphen form is used (``madison-al``, ``wallercounty-tx``). Concatenated slugs
    (``abilenetx``) still satisfy the positive state check via ``host.endswith(state)`` in
    :func:`vendor_page_matches`, but are not treated as an encoded state for rejection: a bare
    place name like ``franklin`` must not be read as Indiana.
    """
    label = vendor_host_label(url_or_host)
    if not label or "-" not in label:
        return None
    tail = label.rsplit("-", 1)[-1]
    if len(tail) == 2 and tail.upper() in STATE_NAMES:
        return tail.upper()
    return None


def vendor_host_agrees_with_state(url_or_host: str, gov: Government) -> bool:
    """False when the host encodes a state other than this government's (#4439)."""
    encoded = vendor_host_state_code(url_or_host)
    if not encoded:
        return True
    return encoded == (gov.state_code or "").upper()


def vendor_page_matches(
    html: str, probe_url: str, gov: Government, *, portal_url: Optional[str] = None
) -> bool:
    """A vendor page is this government's when it names the government and its state.

    The state may also be carried by the slug itself (``abilenetx``, ``madison-al``). A host
    that encodes a *different* state never matches, even when the page names the place (#4439):
    Madison, Missouri must not keep ``madison-al.municodemeetings.com``.
    """
    for url in (probe_url, portal_url):
        if url and not vendor_host_agrees_with_state(url, gov):
            return False
    text = re.sub(r"<[^>]+>", " ", html)
    if not names_government(text, gov):
        return False
    host = vendor_host_label(probe_url)
    return names_state(text, gov) or host.endswith(gov.state_code.lower())


async def probe_vendor_hosts(gov: Government, fetcher: Fetcher) -> list[MeetingSource]:
    """Probe the vendors' own hosts. The probes go to different hosts, so they run together;
    the Fetcher still paces and robots-checks each host (#3048)."""
    urls = vendor_probe_urls(gov)
    pages = await asyncio.gather(*(fetcher.fetch(url, probe=True) for url in urls))
    found: list[MeetingSource] = []
    for url, page in zip(urls, pages):
        if page.outcome != "ok" or not page.html:
            continue
        hit = classify_url(page.final_url)  # a redirect to the vendor's own site is not a portal
        # Match against the probe *and* the final URL: a same-name redirect to another state's
        # portal (madison-mo → madison-al) must not be kept for the probing government (#4439).
        if hit and vendor_page_matches(page.html, url, gov, portal_url=page.final_url):
            platform, canonical, media = hit
            found.append(MeetingSource(platform, canonical, media, "url_pattern"))
    return found


def youtube_query(gov: Government) -> str:
    if gov.jurisdiction_type in ("county", "school_district"):
        return f"{gov.name} {gov.state}"
    return f"City of {gov.name} {gov.state}"


# Words an official government channel title may carry besides its name and state.
_CHANNEL_FILLER = frozenset(
    "the of city town village borough township county parish government gov govt tv gtv official channel "
    "municipal live video videos media meetings council commission commissioners board boc bocc cable access "
    "school schools district isd usd public education".split()
)


def _title_residue(title: str, gov: Government) -> list[str]:
    """Words left in a channel title after removing the government's name, its state and filler words."""
    low = re.sub(r"[^a-z0-9 ]", " ", title.lower())
    for phrase in (_core_name(gov).lower(), gov.state.lower(), gov.state_code.lower()):
        phrase = re.sub(r"[^a-z0-9 ]", " ", phrase)
        if phrase.strip():
            low = re.sub(rf"\b{re.escape(' '.join(phrase.split()))}\b", " ", " ".join(low.split()))
    return [w for w in low.split() if w not in _CHANNEL_FILLER]


def accept_youtube_channel(title: str, description: str, gov: Government) -> bool:
    """Accept only a channel that is plainly this government's own.

    The title must name the government ("City of X", "X County") and hold nothing
    else but the state and filler words like "TV" or "Government", so a Humane
    Society, a health department or a fan page of the same place is rejected. The
    state must be in the title, or in a description that calls the channel official.
    """
    blocked = _NOT_SCHOOL_DISTRICT_WORDS if gov.jurisdiction_type == "school_district" else _NOT_GOVERNMENT_WORDS
    if blocked.search(title) or not names_government(title, gov):
        return False
    if _title_residue(title, gov):
        return False
    if names_state(title, gov):
        return True
    return "official" in description.lower() and (
        gov.state.lower() in description.lower() or names_state(description, gov)
    )


class YouTubeSearchCache:
    """API search results by query, kept on disk so a rerun re-checks them without spending quota."""

    def __init__(self, path: Optional[Path]) -> None:
        self.path = path
        self.items: dict[str, list[dict[str, Any]]] = {}
        if path and path.is_file():
            self.items = json.loads(path.read_text())

    def save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.items, indent=1))


async def youtube_channel_search(
    gov: Government, api_key: str, client: httpx.AsyncClient, cache: Optional[YouTubeSearchCache] = None
) -> tuple[list[MeetingSource], bool, bool]:
    """Search YouTube for this government's official channel.

    Returns ``(hits, spent, answered)``: ``spent`` when an API search was made (100
    quota units; a cached query costs nothing), ``answered`` False when the API
    refused (quota, HTTP error) so nothing was checked.
    """
    query = youtube_query(gov)
    spent = False
    if cache is not None and query in cache.items:
        items = cache.items[query]
    else:
        resp = await client.get(
            YOUTUBE_SEARCH_URL,
            params={"part": "snippet", "type": "channel", "maxResults": 10, "q": query, "key": api_key},
        )
        spent = True
        if resp.status_code != 200:
            logger.warning("YouTube search failed for {}: HTTP {}", gov.jurisdiction_id, resp.status_code)
            return [], spent, False
        items = resp.json().get("items", [])
        if cache is not None:
            cache.items[query] = items
    out: list[MeetingSource] = []
    for item in items:
        snippet = item.get("snippet") or {}
        channel_id = (item.get("id") or {}).get("channelId") or snippet.get("channelId")
        if channel_id and accept_youtube_channel(snippet.get("title", ""), snippet.get("description", ""), gov):
            out.append(MeetingSource("youtube", f"https://www.youtube.com/channel/{channel_id}", "video", "youtube_search"))
    return out[:1], spent, True


# --------------------------------------------------------------------------------
# Survey
# --------------------------------------------------------------------------------


@dataclass
class GovernmentResult:
    government: Government
    website_url: Optional[str]
    website_status: str  # ok | blocked | robots_disallowed | unreachable | missing
    website_reason: Optional[str]
    pages_read: int
    sources: list[MeetingSource]
    youtube_searched: bool = False
    youtube_search_failed: bool = False
    links: list[PageLink] = field(default_factory=list)


async def _open_home(websites: Sequence[str], fetcher: Fetcher) -> tuple[str, str | None, Page | None, str]:
    """The first of a government's addresses that answers: ``(status, reason, page, address used)``."""
    reason = None
    for url in websites:
        page = await fetcher.fetch(url)
        if page.outcome == "ok":
            return "ok", page.reason, page, url
        if page.outcome in ("blocked", "robots_disallowed"):
            return page.outcome, page.reason, None, url  # respect it; don't try the government's other addresses
        reason = page.reason
    return "unreachable", reason, None, websites[-1]


async def read_service_links(gov: Government, websites: Sequence[str], fetcher: Fetcher) -> GovernmentResult:
    """Only the service links (``page_links.SERVICE_KINDS``) on a government's home page: one page, nothing else (#5588)."""
    if not websites:
        return GovernmentResult(gov, None, "missing", None, 0, [])
    status, reason, home, used = await _open_home(websites, fetcher)
    links = extract_page_links(home.html, home.final_url, home.final_url) if home else []
    return GovernmentResult(gov, used, status, reason, int(home is not None), [],
                            links=select_links(lk for lk in links if lk.kind in SERVICE_KINDS))


async def survey_government(gov: Government, websites: Sequence[str], fetcher: Fetcher, max_pages: int) -> GovernmentResult:
    if not websites:
        result = GovernmentResult(gov, None, "missing", None, 0, [])
    else:
        status, reason, home, used = await _open_home(websites, fetcher)
        sources: list[MeetingSource] = []
        found_links: list[PageLink] = []
        pages_read = 0
        if home is not None:
            pages_read = 1
            sources += detect_meeting_sources(home.html, home.final_url)
            found_links += extract_page_links(home.html, home.final_url, home.final_url)
            for link in meeting_page_links(home.html, home.final_url, home.final_url, limit=max_pages):
                sub = await fetcher.fetch(link)  # paced per host by the Fetcher; a robots-disallowed link is skipped
                if sub.outcome == "ok" and sub.html:
                    pages_read += 1
                    sources += detect_meeting_sources(sub.html, sub.final_url)
                    found_links += extract_page_links(sub.html, sub.final_url, home.final_url)
        result = GovernmentResult(gov, used, status, reason, pages_read, sources, links=select_links(found_links))
    # Vendor slugs are built from the place name, so for a school district they reach the
    # city's portal; a city agenda that mentions the district would then pass (#3046).
    if result.website_status != "ok" and gov.jurisdiction_type != "school_district":
        result.sources += await probe_vendor_hosts(gov, fetcher)
    # Drop portals whose host encodes another state (madison-al under Madison, MO) (#4439).
    result.sources = [s for s in result.sources if vendor_host_agrees_with_state(s.url, gov)]
    result.sources = merge_sources(result.sources)
    logger.info(
        "{} ({}): website {} — {} source(s)",
        gov.name, gov.state_code, result.website_status, len(result.sources),
    )
    return result


def youtube_search_order(results: Sequence[GovernmentResult]) -> list[GovernmentResult]:
    """Governments without a video source: nothing found first (blocked sites first), then documents-only."""
    status_rank = {"blocked": 0, "robots_disallowed": 0, "unreachable": 1, "missing": 2, "ok": 3}
    pending = [r for r in results if not any(s.platform in VIDEO_PLATFORMS for s in r.sources)]
    return sorted(pending, key=lambda r: (bool(r.sources), status_rank.get(r.website_status, 9), r.government.jurisdiction_id))


async def run_youtube_searches(
    results: Sequence[GovernmentResult], cap: int, api_key: Optional[str], cache: Optional[YouTubeSearchCache] = None
) -> int:
    """Search for up to ``cap`` governments without a video source. Returns API searches spent."""
    if cap <= 0:
        return 0
    if not api_key:
        logger.warning("--youtube-search set but YOUTUBE_API_KEY is missing; skipping")
        return 0
    spent = 0
    async with httpx.AsyncClient(timeout=20.0) as client:
        for result in youtube_search_order(results)[:cap]:
            result.youtube_searched = True
            try:
                hits, used, answered = await youtube_channel_search(result.government, api_key, client, cache)
            except httpx.HTTPError as exc:
                logger.warning("YouTube search error for {}: {}", result.government.jurisdiction_id, exc)
                result.youtube_search_failed = True
                continue
            result.youtube_search_failed = not answered
            spent += used
            result.sources = merge_sources(result.sources + hits)
    if cache is not None:
        cache.save()
    logger.success("Checked {} governments on YouTube; {} API searches spent ({} quota units)",
                   sum(r.youtube_searched for r in results), spent, spent * 100)
    return spent


def http_status_from_reason(reason: Optional[str]) -> Optional[int]:
    """The HTTP status in a fetch reason such as ``http_403``, else None (#638)."""
    m = re.fullmatch(r"http_(\d{3})", reason or "")
    return int(m.group(1)) if m else None


def bronze_rows(results: Sequence[GovernmentResult], surveyed_at: datetime) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for r in results:
        gov = r.government
        base = {
            "jurisdiction_id": gov.jurisdiction_id,
            "geoid": gov.geoid,
            "state_code": gov.state_code,
            "jurisdiction_type": gov.jurisdiction_type,
            "website_status": r.website_status,
            "website_reason": r.website_reason,
            "website_http_status": http_status_from_reason(r.website_reason),
            "data_center_site_id": sorted(gov.site_ids)[0] if gov.site_ids else None,
            "surveyed_at": surveyed_at,
        }
        if not r.sources:
            rows.append({**base, "platform": NONE_PLATFORM, "url": r.website_url or "", "media": None, "found_on": None})
        for s in r.sources:
            rows.append({**base, "platform": s.platform, "url": s.url, "media": s.media, "found_on": s.found_on})
    return rows


def link_rows(results: Sequence[GovernmentResult], surveyed_at: datetime) -> list[dict[str, Any]]:
    """One row per government x kind x url for ``bronze_jurisdiction_page_link`` (#3051)."""
    rows: list[dict[str, Any]] = []
    for r in results:
        gov = r.government
        for lk in r.links:
            rows.append({
                "jurisdiction_id": gov.jurisdiction_id,
                "jurisdiction_type": gov.jurisdiction_type,
                "state_code": gov.state_code,
                "kind": lk.kind,
                "url": lk.url,
                "link_text": lk.link_text,
                "found_on": lk.found_on,
                "surveyed_at": surveyed_at,
            })
    return rows


def link_counts(results: Sequence[GovernmentResult]) -> dict[str, int]:
    """Saved links per kind, every kind listed (zero included)."""
    counts: Counter[str] = Counter(lk.kind for r in results for lk in r.links)
    return {k: counts.get(k, 0) for k in LINK_KINDS}


def link_counts_text(results: Sequence[GovernmentResult]) -> str:
    return ", ".join(f"{k} {n}" for k, n in link_counts(results).items())


def summarize(results: Sequence[GovernmentResult], matches: Sequence[SiteMatch]) -> dict[str, Any]:
    per_platform: Counter[str] = Counter()
    for r in results:
        for platform in {s.platform for s in r.sources}:
            per_platform[platform] += 1
    nothing = [r for r in results if not r.sources]
    blocked = [r for r in results if r.website_status == "blocked"]
    robots_disallowed = [r for r in results if r.website_status == "robots_disallowed"]
    return {
        "sites": len(matches),
        "sites_city_unmatched": [asdict(m) for m in matches if m.city_status in ("unmatched", "unparsed")],
        "sites_city_cdp": [asdict(m) for m in matches if m.city_status == "cdp"],
        "sites_county_unmatched": [asdict(m) for m in matches if m.county_match == "unmatched"],
        "sites_county_from_zip": [asdict(m) for m in matches if m.county_match == "zip"],
        "governments": len(results),
        "governments_by_type": dict(Counter(r.government.jurisdiction_type for r in results)),
        "website_status": dict(Counter(r.website_status for r in results)),
        "governments_per_platform": dict(per_platform.most_common()),
        "governments_with_video_source": sum(any(s.platform in VIDEO_PLATFORMS for s in r.sources) for r in results),
        "governments_with_no_source": [f"{r.government.name}, {r.government.state_code} ({r.website_status})" for r in nothing],
        "blocked": [
            f"{r.government.name}, {r.government.state_code}: {r.website_url} ({r.website_reason})" for r in blocked
        ],
        "robots_disallowed": [
            f"{r.government.name}, {r.government.state_code}: {r.website_url}" for r in robots_disallowed
        ],
        "page_links_by_kind": link_counts(results),
        "governments_with_links_by_kind": {
            k: sum(any(lk.kind == k for lk in r.links) for r in results) for k in LINK_KINDS
        },
        "youtube_searches": sum(r.youtube_searched for r in results),
        "youtube_searches_failed": [
            f"{r.government.name}, {r.government.state_code}" for r in results if r.youtube_search_failed
        ],
        "readers_to_build": [p for p, _ in per_platform.most_common() if p not in PLATFORMS_ALREADY_READ],
    }


def write_report(results: Sequence[GovernmentResult], matches: Sequence[SiteMatch], summary: dict[str, Any],
                 rows: Sequence[dict[str, Any]], out_dir: Path, stamp: str,
                 links: Sequence[dict[str, Any]] = ()) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"survey_{stamp}.json"
    csv_path = out_dir / f"survey_{stamp}.csv"
    payload = {
        "summary": summary,
        "sites": [asdict(m) for m in matches],
        "governments": [
            {
                **asdict(r.government),
                "website_url": r.website_url,
                "website_status": r.website_status,
                "website_reason": r.website_reason,
                "pages_read": r.pages_read,
                "youtube_searched": r.youtube_searched,
                "youtube_search_failed": r.youtube_search_failed,
                "sources": [asdict(s) for s in r.sources],
                "links": [asdict(lk) for lk in r.links],
            }
            for r in results
        ],
    }
    json_path.write_text(json.dumps(payload, indent=2, default=str))
    with csv_path.open("w", newline="") as fh:
        cols = ["jurisdiction_id", "geoid", "state_code", "jurisdiction_type", "platform", "url", "media",
                "found_on", "website_status", "website_reason", "website_http_status",
                "data_center_site_id", "surveyed_at"]
        writer = csv.DictWriter(fh, fieldnames=cols)
        writer.writeheader()
        writer.writerows(rows)
    link_cols = ["jurisdiction_id", "jurisdiction_type", "state_code", "kind", "url", "link_text", "found_on",
                 "surveyed_at"]
    with (out_dir / f"survey_{stamp}_links.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=link_cols)
        writer.writeheader()
        writer.writerows(links)
    return json_path, csv_path


def print_summary(results: Sequence[GovernmentResult], summary: dict[str, Any]) -> None:
    print(f"\n{'government':<34} {'st':<3} {'type':<13} {'website':<12} sources")
    for r in sorted(results, key=lambda x: (x.government.state_code, x.government.name)):
        plats = ", ".join(sorted({s.platform for s in r.sources})) or "-"
        print(f"{r.government.name[:33]:<34} {r.government.state_code:<3} {r.government.jurisdiction_type[:12]:<13} "
              f"{r.website_status:<12} {plats}")
    print(f"\nGovernments surveyed: {summary['governments']}  website status: {summary['website_status']}")
    print(f"Governments per platform: {summary['governments_per_platform']}")
    print(f"Page links saved, by kind: {summary['page_links_by_kind']}  "
          f"governments with each: {summary['governments_with_links_by_kind']}")
    print(f"No source found: {len(summary['governments_with_no_source'])}  blocked: {len(summary['blocked'])}  "
          f"robots disallowed: {len(summary['robots_disallowed'])}")


def parse_csv(value: Optional[str]) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def progress_line(done: int, total: int, started: float, now: float) -> str:
    """``done/total governments, N/hour, ETA H h M min`` for the batch log (#3048)."""
    elapsed = max(now - started, 1e-9)
    rate = done / elapsed * 3600
    if done <= 0 or rate <= 0:
        return f"{done}/{total} governments, rate unknown"
    eta_min = (total - done) / rate * 60
    return f"{done}/{total} governments, {rate:,.0f}/hour, ETA {int(eta_min // 60)} h {int(eta_min % 60)} min"


async def run(args: argparse.Namespace, wh: Warehouse) -> dict[str, Any]:
    matches: list[SiteMatch] = []
    if args.data_center_sites:
        governments, matches = resolve_site_governments(wh.data_center_sites(), wh)
    else:
        governments = []
    for jid in args.jurisdiction_id or []:
        row = wh.jurisdiction(jid)
        if row is None:
            logger.warning("Unknown jurisdiction_id {}", jid)
        elif all(g.jurisdiction_id != jid for g in governments):
            governments.append(_government(row))
    types = parse_csv(getattr(args, "types", None))
    reread = getattr(args, "reread_none_before", None)
    links_only = bool(getattr(args, "links_only", False))
    if types:
        seen = {g.jurisdiction_id for g in governments}
        rows = wh.governments_with_websites(
            types, parse_csv(getattr(args, "states", None)), bool(getattr(args, "resurvey", False)), args.limit,
            retry_failed=bool(getattr(args, "retry_failed", False)),
            **({"reread_none_before": reread} if reread else {}),
            **({"retry_blocked": True} if getattr(args, "retry_blocked", False) else {}),
            **({"links_only": True, "skip": int(getattr(args, "skip", 0) or 0)} if links_only else {}),
        )
        governments += [g for g in map(_government, rows) if g.jurisdiction_id not in seen]
    if args.limit:
        governments = governments[: args.limit]
    logger.info("Surveying {} governments", len(governments))

    fetcher = Fetcher(concurrency=args.concurrency, timeout_s=args.timeout, use_browser=not args.no_browser)
    gov_sem = asyncio.Semaphore(args.concurrency)

    async def one(gov: Government) -> GovernmentResult:
        async with gov_sem:
            websites = rank_websites(wh.websites(gov.jurisdiction_id), gov)
            if links_only:
                return await read_service_links(gov, websites, fetcher)
            return await survey_government(gov, websites, fetcher, args.max_pages)

    out_dir = Path(args.report_dir) if args.report_dir else repo_root() / "data" / "cache" / "data_center_survey"
    cache = YouTubeSearchCache(out_dir / "youtube_search_cache.json")
    youtube_left = args.youtube_search
    # --batch N saves every N governments, so a run over thousands of sites that stops
    # part way keeps what it surveyed, and the next run skips those (#3046).
    batch = int(getattr(args, "batch", 0) or 0) or max(1, len(governments))
    results: list[GovernmentResult] = []
    rows: list[dict[str, Any]] = []
    all_link_rows: list[dict[str, Any]] = []
    started = time.monotonic()
    async def save(chunk: list[GovernmentResult]) -> None:
        nonlocal youtube_left
        searched = await run_youtube_searches(chunk, youtube_left, os.getenv("YOUTUBE_API_KEY"), cache)
        youtube_left = max(0, youtube_left - (searched or 0))
        now = datetime.now(timezone.utc)
        chunk_rows = [] if links_only else bronze_rows(chunk, now)
        chunk_links = link_rows(chunk, now)
        results.extend(chunk)
        rows.extend(chunk_rows)
        all_link_rows.extend(chunk_links)
        logger.info("Progress: {}; links so far: {}",
                    progress_line(len(results), len(governments), started, time.monotonic()),
                    link_counts_text(results))
        if args.apply and links_only:
            # A site that answered or refused us has its service links renewed (a refusal leaves none). One that timed
            # out keeps the links of its last good read, with that read's date.
            read = [r.government.jurisdiction_id for r in chunk if r.website_status not in ("unreachable", "missing")]
            wh.write_service_links(read, chunk_links)  # type: ignore[attr-defined]
            logger.success("Saved {} service links into {} ({}/{} governments)",
                           len(chunk_links), LINK_TABLE, len(results), len(governments))
        elif args.apply:
            # History first: a crash before the rows are saved leaves these governments
            # unskipped, so the next run reads them again rather than losing their history.
            wh.record_history(chunk)  # type: ignore[attr-defined]
            written = wh.write_rows(chunk_rows, chunk_links)  # type: ignore[attr-defined]
            logger.success(
                "Upserted {} rows into {} and {} links into {} ({}/{} governments)",
                written, TABLE, len(chunk_links), LINK_TABLE, len(results), len(governments),
            )

    # Results are saved in the order governments finish, so one slow site never holds up
    # the batch: the other slots keep working and every N finished are written (#3048).
    tasks = [asyncio.ensure_future(one(g)) for g in governments]
    pending: list[GovernmentResult] = []
    try:
        for fut in asyncio.as_completed(tasks):
            result = await fut
            if reread and result.website_status != "ok":
                # A site that failed this time must not replace what an earlier visit saved.
                logger.info("{}: {} this time; the earlier result is kept", result.government.jurisdiction_id, result.website_status)
                continue
            pending.append(result)
            if len(pending) >= batch:
                chunk, pending = pending, []
                await save(chunk)
        if pending:
            await save(pending)
    finally:
        for t in tasks:
            t.cancel()
        await fetcher.close()

    surveyed_at = datetime.now(timezone.utc)
    summary = summarize(results, matches)
    print_summary(results, summary)
    json_path, csv_path = write_report(results, matches, summary, rows, out_dir, surveyed_at.strftime("%Y%m%dT%H%M%SZ"),
                                    all_link_rows)
    logger.success("Report written: {} and {}", json_path, csv_path)
    if not args.apply:
        logger.info("Dry run: {} rows and {} links not written (use --apply)", len(rows), len(all_link_rows))
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-center-sites", action="store_true", help="survey the governments around every US data center site")
    p.add_argument("--jurisdiction-id", action="append", help="survey this jurisdiction (repeatable)")
    p.add_argument("--types", help=f"survey every government of these types with a website, comma-separated "
                   f"({', '.join(SELECTABLE_TYPES)}); governments already in {TABLE} are skipped")
    p.add_argument("--states", help="with --types, only these state codes, comma-separated (e.g. AL,GA)")
    p.add_argument("--resurvey", action="store_true", help="with --types, include governments already surveyed")
    p.add_argument("--retry-failed", action="store_true",
                   help="with --types, read again governments whose site was unreachable or missing last time "
                   "(never blocked ones)")
    p.add_argument("--retry-blocked", action="store_true",
                   help=f"with --types, read once more only governments whose site refused us before {HOME_LINE_RETRY_SINCE}, when "
                   "the survey had no home-line retry (#5779)")
    p.add_argument("--reread-none-before", metavar="YYYY-MM-DD", type=lambda v: date.fromisoformat(v).isoformat(),
                   help="with --types, read again only governments whose site answered before this date and gave no meeting "
                   "source; a site that fails this time keeps its earlier rows, so use --batch rather than --limit to run it in parts (#4371)")
    p.add_argument("--links-only", action="store_true",
                   help="with --types, read only the home page of each government whose site answered last time, largest "
                   "places first, and renew only its permits, license, trash and short-term rental links (#5588)")
    p.add_argument("--skip", type=int, default=0, metavar="N",
                   help="with --links-only, start after the N largest places: carry on a run that stopped part way")
    p.add_argument("--youtube-search", type=int, default=0, metavar="N",
                   help="at most N YouTube Data API channel searches (100 units each; default 0)")
    p.add_argument("--apply", action="store_true", help=f"write {TABLE} (dry run by default)")
    p.add_argument("--max-pages", type=int, default=10, help="meeting-ish pages to read per site besides the homepage")
    p.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY)
    p.add_argument("--timeout", type=float, default=20.0, help="seconds per request")
    p.add_argument("--no-browser", action="store_true", help="never render JavaScript-built pages in a browser")
    p.add_argument("--limit", type=int, default=0, help="survey only the first N governments")
    p.add_argument("--batch", type=int, default=0, metavar="N",
                   help="with --apply, save every N governments (default 0: once, at the end); use 200 for big runs")
    p.add_argument("--report-dir", help="report folder (default data/cache/data_center_survey under the repo root)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.data_center_sites and not args.jurisdiction_id and not args.types:
        build_parser().error("give --data-center-sites, --jurisdiction-id or --types")
    if args.reread_none_before and not args.types:
        build_parser().error("--reread-none-before needs --types")
    if args.links_only and (not args.types or args.reread_none_before or args.resurvey or args.retry_failed
                            or args.youtube_search or args.data_center_sites):
        build_parser().error("--links-only goes with --types, --states, --limit, --skip and --batch only")
    if args.retry_blocked and (not args.types or args.retry_failed or args.resurvey or args.reread_none_before
                               or args.links_only):
        build_parser().error("--retry-blocked goes with --types, --states, --limit and --batch only")
    if args.skip and not args.links_only:
        build_parser().error("--skip needs --links-only")
    if args.types and set(parse_csv(args.types)) - set(SELECTABLE_TYPES):
        build_parser().error(f"--types must be some of {', '.join(SELECTABLE_TYPES)}")
    try:
        from dotenv import load_dotenv

        load_dotenv(repo_root() / ".env")
    except ImportError:
        pass
    wh = PgWarehouse()
    try:
        asyncio.run(run(args, wh))
    finally:
        wh.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
