#!/usr/bin/env python3
"""Discover candidate YouTube channels for county and municipality jurisdictions missing channel mappings.

Outputs a CSV suitable for manual review and downstream catalog loading.

With ``--load``, found channels are fed to ``load_channel_candidates_to_catalog.py`` in batches (every
``--load-batch-size`` channels or ``--load-batch-seconds``, at the end of each state and on exit), so bronze
scraped-channel columns (and ``discovered_at``) update as loads land — the Discover dashboard clock (#740, #4586).

Speed (#4586): each place's own website is read first, several places at once (``--site-pool``, one request at a
time per host); a channel the site gives ends the place, with no guessed handles and no API search. Places come
best first within each state: population descending. States still run one after another, so a big place in a later
state waits for every place in the states before it; ``--order launch-first`` puts the launch set (counties and cities
at or above ``--launch-min-population``) of every state first.

The dashboard's Stop sends SIGTERM; :func:`install_stop_handler` turns it into the same stop as Ctrl-C, so the waiting
batch is loaded and stamped before the run ends.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import itertools
import json
import re
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Awaitable, Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, TypeVar
from zoneinfo import ZoneInfo

import psycopg2
from core_lib.paths import repo_root
from dotenv import load_dotenv
from loguru import logger

_REPO_ROOT = repo_root(__file__)
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scrapers.youtube.channel_page_proof import METHOD as PAGE_PROOF_METHOD
from scrapers.youtube.channel_page_proof import (
    NEEDS_PROOF,
    PAGES_FILE,
    NameIndex,
    PageProver,
    PageRefused,
    PageStore,
)
from scrapers.youtube.discover_action_log import (
    DiscoverIssueStats,
    is_homepage_timeout,
    write_discover_action_required,
)
from scrapers.youtube.discover_progress import (
    SPECIAL_DISTRICTS_TABLE,
    ensure_channel_checked_column,
    ensure_scraped_tables,
    ensure_site_checked_column,
    stamp_channel_checked,
    stamp_site_checked,
)
from scrapers.youtube.discover_speed import (
    DEFAULT_LOAD_BATCH_ROWS,
    DEFAULT_LOAD_BATCH_SECONDS,
    DEFAULT_SITE_POOL,
    DiscoverTimer,
    FoundBatch,
    SharedSiteReads,
    SitePoolSizer,
    SiteReadPool,
    is_malformed_website_url,
    is_youtube_url,
    parse_site_pool,
)
from scrapers.youtube.vpn_guard import (
    VpnRequiredError,
    exit_if_vpn_off,
    wait_until_vpn_up,
)
from scrapers.youtube.youtube_api_keys import YouTubeKeyPool
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery

_T = TypeVar("_T")
_DEFAULT_WAIT_UNTIL_VPN_UP = wait_until_vpn_up

_LOAD_SCRIPT = (
    _REPO_ROOT
    / "packages/scrapers/src/scrapers/youtube/load_channel_candidates_to_catalog.py"
)


def resolve_database_url(explicit: str | None, *, target: str = "dev") -> str:
    from core_lib.db import resolve_target_database_url

    load_dotenv(_REPO_ROOT / ".env")
    cleaned = (explicit or "").strip()
    if cleaned:
        return cleaned
    return resolve_target_database_url(target)  # type: ignore[arg-type]


# A place searched with no channel found is not searched again for 60 days (was 7; #3563).
DEFAULT_RECHECK_AFTER_DAYS = 60
# --load catalogs the last few meetings, not the channel's history (#3563).
# 20 in 45 days (#5170, was 5 in 30): Vacaville's council meetings sat behind a week of holiday event clips.
DEFAULT_MAX_VIDEOS = 20
DEFAULT_DAYS = 45
# Launch set (#3563): every county, and every city of this many people or more, in public.jurisdictions.
DEFAULT_LAUNCH_MIN_POPULATION = 10_000
ORDER_CHOICES: tuple[str, ...] = ("checked", "launch-first", "largest-first")
# --order largest-first (#5149): each band runs over every state before the next one starts.
POPULATION_BANDS: tuple[int, ...] = (100_000, 50_000, 25_000, 10_000, 0)
PHASES: tuple[str, ...] = ("sites", "search")
LAUNCH_FILTERS: tuple[str, ...] = ("only", "exclude")
# Census status of places with no working government: S = statistical (census designated places), I = inactive,
# N = nonfunctioning. They hold no meetings, so they have no channel to find (#3905).
_NO_GOVERNMENT_FUNCSTATS = "'S', 'I', 'N'"
DEFAULT_ENTITIES: tuple[str, ...] = ("counties", "cities", "townships", "school_districts", "special_districts")
# Late passes, each over every state in turn, after every state's counties, cities and towns: school districts
# (owner, 2026-12-20, #4937: "prioritize cities and towns before schools"), then special districts (owner,
# 2026-12-18, #4557).
LATE_PASSES: tuple[tuple[str, ...], ...] = (("school_districts",), ("special_districts",))
LATE_ENTITIES: tuple[str, ...] = tuple(e for late_pass in LATE_PASSES for e in late_pass)
_ENTITY_SPEC: dict[str, tuple[str, str]] = {
    "counties": ("county", "bronze.bronze_jurisdictions_counties_scraped"),
    "cities": ("municipality", "bronze.bronze_jurisdictions_municipalities_scraped"),
    "municipalities": ("municipality", "bronze.bronze_jurisdictions_municipalities_scraped"),
    "townships": ("township", "bronze.bronze_jurisdictions_townships_scraped"),
    "school_districts": ("school_district", "bronze.bronze_jurisdictions_school_districts_scraped"),
    "special_districts": ("special_district", SPECIAL_DISTRICTS_TABLE),
}


def parse_entities(raw: str | Iterable[str] | None) -> tuple[str, ...]:
    """Parse ``--entities`` (e.g. ``'counties,cities,townships,school_districts'``) into deduplicated names (#1593, #3072, #4557)."""
    if raw is None:
        return DEFAULT_ENTITIES
    parts = raw.split(",") if isinstance(raw, str) else list(raw)
    out: list[str] = []
    for part in parts:
        key = str(part).strip().lower()
        if not key:
            continue
        if key not in _ENTITY_SPEC:
            raise ValueError(
                f"Unknown entity {part!r}; expected a comma-separated subset of {', '.join(DEFAULT_ENTITIES)}"
            )
        if key not in out:
            out.append(key)
    if not out:
        raise ValueError(f"--entities must include at least one of {', '.join(DEFAULT_ENTITIES)}")
    return tuple(out)


def launch_set_sql(alias: str = "p") -> str:
    """SQL boolean: the ``public.jurisdictions`` row ``alias`` is in the launch set (#3563).

    Every county, and every city of ``%(launch_pop)s`` people or more (3,146 counties and 3,133 cities today).
    """
    return (
        f"COALESCE({alias}.is_government, false) AND ({alias}.jurisdiction_type = 'county' "
        f"OR ({alias}.jurisdiction_type = 'city' AND COALESCE({alias}.population, 0) >= %(launch_pop)s))"
    )


def missing_jurisdictions_sql(
    *,
    entity: str = "counties",
    with_cohort: bool,
    recheck_after_days: int,
    launch: str | None = None,
    population_band: bool = False,
) -> str:
    """SQL for counties or municipalities Discover should search this run (#1591, #1593).

    A jurisdiction is done when it has a channel in ``int_events_channels`` (matched on
    ``jurisdiction_id``) or a channel id/url on its scraped bronze row, which is
    the same "done" the dashboard counts. Ids are ``<slug>_<geoid>``; the old
    ``LIKE 'county_%'`` filter matched nothing, so every county was re-searched
    every run. Jurisdictions whose site check and YouTube search both finished within
    ``recheck_after_days`` (``channel_checked_at``) are skipped, and the rest come
    never-checked first, then oldest check, so a run that stops resumes where it left
    off instead of restarting at the top of the alphabet. A fresh ``site_checked_at``
    does not drop the place: the website fetch is skipped later and the search stays
    queued (#3693).

    ``launch`` (#3563): ``"only"`` keeps the launch set (counties and cities of 10,000+), ``"exclude"`` keeps the
    rest, ``None`` keeps both.

    ``population_band`` (#5149) keeps places from ``%(min_pop)s`` people up to, not including, ``%(max_pop)s`` (null =
    no ceiling). A place with no population counts as 0.
    """
    if launch is not None and launch not in LAUNCH_FILTERS:
        raise ValueError(f"Unknown launch filter {launch!r}; expected one of {', '.join(LAUNCH_FILTERS)}")
    key = (entity or "").strip().lower()
    if key not in _ENTITY_SPEC:
        raise ValueError(f"Unknown entity {entity!r}; expected one of {', '.join(DEFAULT_ENTITIES)}")
    if key == "special_districts":
        return special_districts_sql(with_cohort=with_cohort, recheck_after_days=recheck_after_days, launch=launch)
    jtype, scraped_table = _ENTITY_SPEC[key]
    gov_scoped = key in ("cities", "municipalities", "townships", "school_districts")
    # public.jurisdictions gives the population for the best-first order (#4586), the launch set and is_government.
    launch_join = "\n        LEFT JOIN public.jurisdictions p ON p.jurisdiction_id = j.jurisdiction_id"
    sql = f"""
        SELECT
            j.jurisdiction_id,
            j.geoid,
            j.name AS county_name,
            COALESCE(w.website_url, '') AS website_url,
            COALESCE(s.payload->'youtube_channels', '[]'::jsonb) AS scraped_youtube_channels,
            s.homepage_url AS scraped_homepage_url,
            s.discovered_at,
            s.site_checked_at,
            p.population,
            s.channel_checked_at
        FROM intermediate.int_jurisdictions j
        LEFT JOIN (
            -- One pass over the websites: the table has no index, so a lookup per place scanned it each time (#5149).
            SELECT DISTINCT ON (iw.jurisdiction_id) iw.jurisdiction_id, iw.website_url
            FROM intermediate.int_jurisdiction_websites iw
            WHERE iw.website_url IS NOT NULL
              AND BTRIM(iw.website_url) <> ''
            ORDER BY iw.jurisdiction_id, iw.website_source NULLS LAST, iw.website_url
        ) w ON w.jurisdiction_id = j.jurisdiction_id
        LEFT JOIN {scraped_table} s
          ON s.usps = j.state_code
         AND s.geoid = j.geoid{launch_join}
        WHERE j.state_code = %(state)s
          AND j.jurisdiction_type = '{jtype}'
          AND COALESCE(j.funcstat, '') NOT IN ({_NO_GOVERNMENT_FUNCSTATS})
          AND COALESCE(NULLIF(s.youtube_channel_id, ''), NULLIF(s.youtube_channel_url, '')) IS NULL
          AND NOT EXISTS (
              SELECT 1
              FROM intermediate.int_events_channels c
              WHERE c.jurisdiction_id = j.jurisdiction_id
          )
    """
    if recheck_after_days > 0:
        sql += """
          AND (s.channel_checked_at IS NULL
               OR s.channel_checked_at < NOW() - make_interval(days => %(recheck_days)s))
    """
    if gov_scoped:
        sql += "          AND (COALESCE(p.is_government, false) OR NULLIF(p.website_url, '') IS NOT NULL)\n"
    if with_cohort:
        sql += "          AND j.jurisdiction_id = ANY(%(jids)s)\n"
    if launch == "only":
        sql += f"          AND ({launch_set_sql('p')})\n"
    elif launch == "exclude":
        sql += f"          AND NOT COALESCE(({launch_set_sql('p')}), false)\n"
    if population_band:
        sql += (
            "          AND COALESCE(p.population, 0) >= %(min_pop)s"
            " AND (%(max_pop)s::bigint IS NULL OR COALESCE(p.population, 0) < %(max_pop)s)\n"
        )
    # Best first (#4586): never-checked before rechecks, then the most people first, so a run that stops early has
    # done the places that matter. Ties (and places with no population) keep the old oldest-check, then name order.
    sql += (
        "        ORDER BY (s.channel_checked_at IS NOT NULL), p.population DESC NULLS LAST,"
        " s.channel_checked_at ASC NULLS FIRST, j.name"
    )
    return sql


def special_districts_sql(*, with_cohort: bool, recheck_after_days: int, launch: str | None = None) -> str:
    """SQL for the special districts Discover should search this run (#4557).

    Special districts come from ``public.special_districts`` (Census government units), not int_jurisdictions, and
    their progress lives in their own scraped table, keyed on the Census id. Done and recheck rules match the other
    types. Never-checked districts come first, those with a website first among them, since the website check is
    free and finds most channels. No special district is in the launch set, so ``launch="only"`` selects none.
    """
    if launch is not None and launch not in LAUNCH_FILTERS:
        raise ValueError(f"Unknown launch filter {launch!r}; expected one of {', '.join(LAUNCH_FILTERS)}")
    sql = f"""
        SELECT
            sd.jurisdiction_id,
            sd.census_gov_id AS geoid,
            sd.name AS county_name,
            COALESCE(sd.website_url, '') AS website_url,
            COALESCE(s.payload->'youtube_channels', '[]'::jsonb) AS scraped_youtube_channels,
            s.homepage_url AS scraped_homepage_url,
            s.discovered_at,
            s.site_checked_at,
            NULL::bigint AS population,
            s.channel_checked_at
        FROM public.special_districts sd
        LEFT JOIN {SPECIAL_DISTRICTS_TABLE} s
          ON s.usps = sd.state_code
         AND s.geoid = sd.census_gov_id
        WHERE sd.state_code = %(state)s
          AND NULLIF(sd.census_gov_id, '') IS NOT NULL
          AND COALESCE(NULLIF(s.youtube_channel_id, ''), NULLIF(s.youtube_channel_url, '')) IS NULL
          AND NOT EXISTS (
              SELECT 1
              FROM intermediate.int_events_channels c
              WHERE c.jurisdiction_id = sd.jurisdiction_id
          )
    """
    if recheck_after_days > 0:
        sql += """
          AND (s.channel_checked_at IS NULL
               OR s.channel_checked_at < NOW() - make_interval(days => %(recheck_days)s))
    """
    if with_cohort:
        sql += "          AND sd.jurisdiction_id = ANY(%(jids)s)\n"
    if launch == "only":
        sql += "          AND false\n"
    # No population for a district: its full-time staff (Census of Governments) is the best size we hold (#4586).
    sql += (
        "        ORDER BY (s.channel_checked_at IS NOT NULL), (NULLIF(sd.website_url, '') IS NULL),"
        " sd.full_time_employees DESC NULLS LAST, s.channel_checked_at ASC NULLS FIRST, sd.name"
    )
    return sql


def missing_counties_sql(
    *, with_cohort: bool, recheck_after_days: int
) -> str:
    """Backward-compatible wrapper for county selection SQL (#1591)."""
    return missing_jurisdictions_sql(
        entity="counties", with_cohort=with_cohort, recheck_after_days=recheck_after_days
    )


def fetch_missing_jurisdictions(
    database_url: str,
    state_code: str,
    *,
    entity: str = "counties",
    data_center_jids: frozenset[str] | None = None,
    recheck_after_days: int = DEFAULT_RECHECK_AFTER_DAYS,
    launch: str | None = None,
    launch_min_population: int = DEFAULT_LAUNCH_MIN_POPULATION,
    band: tuple[int, int | None] | None = None,
) -> list[dict[str, Any]]:
    recheck = max(0, int(recheck_after_days))
    key = (entity or "").strip().lower()
    if key not in _ENTITY_SPEC:
        raise ValueError(f"Unknown entity {entity!r}; expected one of {', '.join(DEFAULT_ENTITIES)}")
    jtype, _ = _ENTITY_SPEC[key]
    sql = missing_jurisdictions_sql(
        entity=key,
        with_cohort=data_center_jids is not None,
        recheck_after_days=recheck,
        launch=launch,
        population_band=band is not None and key != "special_districts",
    )
    params: dict[str, Any] = {
        "state": state_code,
        "recheck_days": recheck,
        "launch_pop": int(launch_min_population),
    }
    if band is not None:
        params["min_pop"], params["max_pop"] = band
    if data_center_jids is not None:
        params["jids"] = list(data_center_jids)

    with psycopg2.connect(database_url) as conn:
        # Progress columns and townships/school_districts scraped tables are ensured before querying (#3072).
        if key in ("townships", "school_districts", "special_districts"):
            ensure_scraped_tables(conn)
        ensure_channel_checked_column(conn)
        ensure_site_checked_column(conn)
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

    return [
        {
            "jurisdiction_id": r[0],
            "geoid": r[1],
            "county_name": r[2],
            "jurisdiction_type": jtype,
            "entity": key,
            "website_url": r[3] or "",
            "scraped_youtube_channels": r[4] or [],
            "scraped_homepage_url": r[5] or "",
            "scraped_discovered_at": r[6].isoformat() if r[6] else "",
            "site_checked_at": r[7],
            "population": int(r[8]) if r[8] is not None else None,
            "channel_checked_at": r[9],
        }
        for r in rows
    ]


_BEST_FIRST_ENTITY_RANK: dict[str, int] = {
    "county": 0,
    "counties": 0,
    "city": 1,
    "cities": 1,
    "municipality": 1,
    "municipalities": 1,
    "town": 2,
    "towns": 2,
    "township": 2,
    "townships": 2,
    "school_district": 3,
    "school_districts": 3,
    "special_district": 4,
    "special_districts": 4,
}


def best_first(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A state's places across entity types, best first (#4586, #4686).

    Never-checked places before rechecks; then counties, cities, towns/townships, school districts (#4937), and special
    districts; then population descending (places with no population keep queue order after those with one). Stable,
    so each type's own SQL order holds among ties.
    """

    def key(row: dict[str, Any]) -> tuple[bool, int, bool, int]:
        population = row.get("population")
        raw_entity = str(row.get("entity") or row.get("jurisdiction_type") or "").strip().lower()
        rank = _BEST_FIRST_ENTITY_RANK.get(raw_entity, 5)
        return (
            row.get("channel_checked_at") not in (None, ""),
            rank,
            population is None,
            -int(population or 0),
        )

    return sorted(rows, key=key)


def fetch_missing_counties(
    database_url: str,
    state_code: str,
    *,
    data_center_jids: frozenset[str] | None = None,
    recheck_after_days: int = DEFAULT_RECHECK_AFTER_DAYS,
) -> list[dict[str, Any]]:
    return fetch_missing_jurisdictions(
        database_url,
        state_code,
        entity="counties",
        data_center_jids=data_center_jids,
        recheck_after_days=recheck_after_days,
    )


def _scraped_channel_needs_pattern_gate(channel: dict[str, Any]) -> bool:
    """True when a stored scraped candidate is a pattern_match guess or has only a page-tab title (#3342)."""
    from scrapers.youtube.pattern_match_gate import (
        _JUNK_CHANNEL_TITLES,
        is_pattern_match_discovery,
    )

    if is_pattern_match_discovery(channel):
        return True
    title_l = str(channel.get("channel_title") or "").strip().lower()
    return title_l in _JUNK_CHANNEL_TITLES


def _scraped_channel_rejection(
    channel: dict[str, Any],
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str,
    website_url: str,
) -> tuple[str, str] | None:
    """Return ``(outcome, reason)`` when a stored scraped candidate fails the pattern-match gate (#3342)."""
    if not _scraped_channel_needs_pattern_gate(channel):
        return None

    from scrapers.discovery.channel_government_mismatch import (
        title_names_other_government,
    )
    from scrapers.youtube.pattern_match_gate import passes_pattern_match_gate

    title = str(channel.get("channel_title") or "")
    description = str(channel.get("channel_description") or "")
    if not passes_pattern_match_gate(
        channel_title=title,
        channel_description=description,
        jurisdiction_name=jurisdiction_name,
        jurisdiction_state_code=state_code,
        jurisdiction_homepage=website_url or "",
        external_links=channel.get("external_links"),
        backlinks_to_jurisdiction=channel.get("back_links_to_jurisdiction_website"),
    ):
        return ("rejected_pattern_gate", "missing_state_backlink_or_meeting_signal")

    other_gov = title_names_other_government(
        title,
        jurisdiction_name=jurisdiction_name,
        jurisdiction_type=jurisdiction_type,
        state_code=state_code,
        channel_url=str(channel.get("channel_url") or ""),
    )
    if other_gov:
        return ("rejected_other_government", other_gov)
    return None


def choose_scraped_channel(
    channels: Any,
    *,
    jurisdiction_name: str = "",
    jurisdiction_type: str = "county",
    state_code: str = "",
    website_url: str = "",
    rejected_out: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Pick the best website-scraped candidate that passes the pattern-match gate (#3342)."""
    if not isinstance(channels, list):
        return {}

    def score(channel: dict[str, Any]) -> tuple[int, int, int]:
        method = str(channel.get("discovery_method") or "")
        confidence = float(channel.get("confidence") or 0)
        videos = int(channel.get("video_count") or 0)
        method_bonus = 2 if method == "website_scrape" else 1 if method == "pattern_match" else 0
        return (method_bonus, int(confidence * 1000), videos)

    usable = [c for c in channels if isinstance(c, dict) and (c.get("channel_id") or c.get("channel_url"))]
    if not usable:
        return {}
    usable.sort(key=score, reverse=True)

    for candidate in usable:
        rejection = _scraped_channel_rejection(
            candidate,
            jurisdiction_name=jurisdiction_name,
            jurisdiction_type=jurisdiction_type,
            state_code=state_code,
            website_url=website_url,
        )
        if rejection is not None:
            outcome, reason = rejection
            if rejected_out is not None:
                rejected_out.append(
                    {
                        "channel_url": str(candidate.get("channel_url") or ""),
                        "checked_at": datetime.now(UTC).isoformat(),
                        "discovery_method": str(candidate.get("discovery_method") or "pattern_match"),
                        "outcome": outcome,
                        "http_status": None,
                        "reason": reason,
                        "channel_id": candidate.get("channel_id"),
                        "channel_title": str(candidate.get("channel_title") or "")[:500],
                    }
                )
            continue
        return candidate
    return {}


_OWN_SITE_METHODS = ("website_scrape", "website_embed")


def _searched_channel_rejection(
    channel: dict[str, Any],
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str,
    website_url: str,
) -> tuple[str, str] | None:
    """Return ``(outcome, reason)`` when a search hit or a guessed handle isn't shown to be this place's channel (#3905).

    A channel the place's own website links or embeds is accepted. Any other must not name another government, and must
    either pass the pattern-match gate, or name this place as a government with its state or its own website behind it.
    """
    from scrapers.discovery.channel_government_mismatch import (
        handle_text,
        title_names_jurisdiction,
        title_names_other_government,
    )
    from scrapers.youtube.pattern_match_gate import passes_pattern_match_gate

    method = str(channel.get("discovery_method") or "")
    if any(own in method for own in _OWN_SITE_METHODS):
        return None

    title = str(channel.get("channel_title") or "")
    url = str(channel.get("channel_url") or "")
    description = str(channel.get("channel_description") or "")
    other_gov = title_names_other_government(
        title,
        jurisdiction_name=jurisdiction_name,
        jurisdiction_type=jurisdiction_type,
        state_code=state_code,
        channel_url=url,
    )
    if other_gov:
        return ("rejected_other_government", other_gov)

    if _names_another_body(title, jurisdiction_name, jurisdiction_type):
        return ("rejected_search_gate", "names_another_body")

    links_back = channel.get("back_links_to_jurisdiction_website")
    if passes_pattern_match_gate(
        channel_title=title,
        channel_description=description,
        jurisdiction_name=jurisdiction_name,
        jurisdiction_state_code=state_code,
        jurisdiction_homepage=website_url or "",
        external_links=channel.get("external_links"),
        backlinks_to_jurisdiction=links_back,
    ):
        return None

    named_text = " ".join(t for t in (title, handle_text(url)) if t)
    # The whole name, because the title reader keeps one word of it: "City of Richmond" isn't Richmond Hill.
    whole_name = _plain_words(jurisdiction_name) in _plain_words(named_text)
    own_website = (
        bool(links_back)
        or bool(channel.get("domain_in_description"))
        or _mentions_host(description, website_url)
    )
    names_government = (
        whole_name
        and title_names_jurisdiction(
            named_text, jurisdiction_name=jurisdiction_name, jurisdiction_type=jurisdiction_type
        )
    ) or _run_together_name(title, handle_text(url), jurisdiction_name, jurisdiction_type) or _only_names_government(
        title, jurisdiction_name, state_code
    ) or (
        (jurisdiction_type or "").strip().lower() == "school_district"
        and _title_names_school_district_board(named_text, jurisdiction_name)
    )
    if own_website and (names_government or whole_name):
        return None
    if not names_government:
        return ("rejected_search_gate", "title_does_not_name_this_government")
    if _names_state(title, description, state_code):
        return None
    return ("rejected_search_gate", "nothing_ties_it_to_the_state_or_website")


def _plain_words(text: str) -> str:
    """Lower-case words with single spaces, for whole-name matches: ``"St. Mary's"`` -> ``" st mary s "``."""
    return f" {' '.join(re.findall(r'[a-z0-9]+', (text or '').lower()))} "


# Longest first, so "unified school district" is stripped before "school district".
_SCHOOL_DISTRICT_NAME_TAILS = (
    "independent school district",
    "consolidated school district",
    "unified school district",
    "school district",
    "board of education",
    "public schools",
    "city schools",
    "county schools",
)
# A searched school-board channel often uses one of these instead of the district's legal name (#4927).
_SCHOOL_BOARD_TITLE_FORMS = (
    "board of education",
    "public schools",
    "city schools",
    "county schools",
    "schools",
)
_SINGLE_SCHOOL_RE = re.compile(
    r"\b(?:high school|middle school|elementary|football|athletics)\b",
    re.IGNORECASE,
)


def _school_district_place(jurisdiction_name: str) -> str:
    """The place a school district is named for: ``Winston County School District`` -> ``winston county``."""
    name = _plain_words(jurisdiction_name).strip()
    for tail in _SCHOOL_DISTRICT_NAME_TAILS:
        if name.endswith(f" {tail}"):
            return name[: -(len(tail) + 1)].strip()
        if name == tail:
            return ""
    return name


def _title_names_school_district_board(title: str, jurisdiction_name: str) -> bool:
    """True when ``title`` names this district's place with a school-board form (#4927).

    ``Winston County Schools`` and ``Winston County Board of Education`` name Winston County
    School District. A single school (``Maricopa High School Football``), another district, a
    sheriff, a newsroom, or the city's own channel (``City of Valdez, Alaska``) do not.
    """
    place = _school_district_place(jurisdiction_name)
    if len(place) < 3:
        return False
    words = _plain_words(title)
    if f" {place} " not in words:
        return False
    if _SINGLE_SCHOOL_RE.search(title or "") and not _SINGLE_SCHOOL_RE.search(jurisdiction_name or ""):
        return False
    return any(f" {form} " in words for form in _SCHOOL_BOARD_TITLE_FORMS)


# A school district, sheriff, church or newsroom carries the place's name but isn't its governing body.
_OTHER_BODY_RE = re.compile(
    r"\b(?:schools?|isd|sheriff\w*|police|fire|library|libraries|church|ministries|chamber|museum|tourism|visitors?|"
    r"humane|animal|extension|4-h|democrats?|democratic|republicans?|party|realty|real estate|news|radio|hospital|"
    r"university|college)\b",
    re.IGNORECASE,
)


def _names_another_body(title: str, jurisdiction_name: str, jurisdiction_type: str) -> bool:
    """True when ``title`` names a body that isn't the place's government (a school, sheriff, church, newsroom).

    A special district's own name can hold one of those words (a fire, library or hospital district), so for one only
    the words outside its name count: "North Tahoe Fire Protection District" is that district, "North Tahoe Fire
    Department" is not the North Tahoe Public Utility District (#4557). A school district's name holds "school", so
    the same goes for it: "Maricopa Unified School District" is that district (#4922).
    """
    if (jurisdiction_type or "").strip().lower() in ("special_district", "school_district"):
        own = set(_plain_words(jurisdiction_name).split())
        if "school" in own:
            # "Winston County Schools" and "Katy ISD" are those districts' own names.
            own.update({"schools", "isd", "cisd", "usd"})
        title = " ".join(w for w in _plain_words(title).split() if w not in own)
    return _OTHER_BODY_RE.search(title) is not None


_GOVERNMENT_WORDS = frozenset(
    ["city", "town", "village", "borough", "county", "parish", "government", "govt", "gov", "council", "commission", "commissioners", "board", "meeting", "meetings", "unified", "consolidated", "metro"]
)
_FILLER_WORDS = frozenset(["of", "the", "municipal", "public", "youtube", "official", "channel", "tv", "live", "video", "videos", "and"])


def _state_name(state_code: str) -> str:
    from scrapers.discovery.channel_government_mismatch import STATE_NAMES

    return STATE_NAMES.get((state_code or "").strip().upper(), "")


def _names_state(title: str, description: str, state_code: str) -> bool:
    """True when the text names the state, without taking "in", "or", "me" or "ok" for a state code.

    The full name counts anywhere. The two-letter code counts after a comma, in brackets, or in capitals in a title
    that isn't all capitals.
    """
    code, full = (state_code or "").strip().upper(), _state_name(state_code)
    text = f"{title} . {description}"
    if full and re.search(rf"(?<![a-z])(?<!west ){re.escape(full)}(?![a-z])", text.lower()):
        return True
    if not re.fullmatch(r"[A-Z]{2}", code):
        return False
    if re.search(rf"(?:,\s*|\(){code}\b", text):
        return True
    return not title.isupper() and re.search(rf"(?:\b|(?<=[a-z])){code}\b", title) is not None


def _only_names_government(title: str, jurisdiction_name: str, state_code: str) -> bool:
    """True for a title that is the place, its state and government words only: ``Rome GA City Government``."""
    words, name = _plain_words(title), _plain_words(jurisdiction_name)
    if name not in words:
        return False
    left = words.replace(name, " ", 1)
    full = _state_name(state_code)
    if full:
        left = left.replace(f" {full} ", " ")
    rest = set(left.split()) - {(state_code or "").lower()}
    return bool((rest | set(name.split())) & _GOVERNMENT_WORDS) and rest <= _GOVERNMENT_WORDS | _FILLER_WORDS


def _run_together_name(title: str, handle: str, jurisdiction_name: str, jurisdiction_type: str) -> bool:
    """True for a title or handle that is the government's name with no spaces: ``CityOfTitusville``."""
    words = _plain_words(jurisdiction_name).split()
    if words and words[-1] in ("county", "parish", "borough"):
        words = words[:-1]
    name = "".join(words)
    if len(name) < 4:
        return False
    if jurisdiction_type == "county":
        names = {f"{name}county", f"{name}parish", f"{name}borough", f"countyof{name}"}
    else:
        names = {f"{kind}of{name}" for kind in ("city", "town", "village", "borough")} | {f"{name}city"}
    return any(_plain_words(text).replace(" ", "").startswith(tuple(names)) for text in (title, handle) if text)


def _mentions_host(description: str, website_url: str) -> bool:
    """True when the channel's description gives the place's own website address."""
    host = re.sub(r"^https?://", "", (website_url or "").strip().lower()).split("/")[0].removeprefix("www.")
    return "." in host and re.search(rf"(?<![a-z0-9-]){re.escape(host)}(?![a-z0-9-])", description.lower()) is not None


def choose_searched_channel(
    channels: Any,
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str,
    website_url: str,
    rejected_out: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The first candidate that is shown to be this place's own channel, or ``{}`` (#3905)."""
    for candidate in channels or []:
        if not isinstance(candidate, dict):
            continue
        rejection = _searched_channel_rejection(
            candidate,
            jurisdiction_name=jurisdiction_name,
            jurisdiction_type=jurisdiction_type,
            state_code=state_code,
            website_url=website_url,
        )
        if rejection is None:
            return candidate
        if rejected_out is not None:
            rejected_out.append({**candidate, "outcome": rejection[0], "reason": rejection[1]})
    return {}


def names_only_the_government(title: str, name: str, state_code: str, jurisdiction_type: str) -> bool:
    """True for "City of Irvine" or "CityofModesto", not "Community Foundation of Whitley County"."""
    if _only_names_government(title, name, state_code):
        return True
    base, _, last = name.rpartition(" ")
    if jurisdiction_type == "county" and base and _only_names_government(title, f"{last} of {base}", state_code):
        return True
    words = _plain_words(title).split()
    state = {(state_code or "").lower(), *_state_name(state_code).split()}
    # The whole title counts: "Tama County Against Turbines" starts like the county and isn't it.
    return any(
        _run_together_name(word, "", name, jurisdiction_type)
        and set(words[:i] + words[i + 1 :]) <= _GOVERNMENT_WORDS | _FILLER_WORDS | state
        for i, word in enumerate(words)
    )


_KIND_OF_TYPE = {"county": "county", "municipality": "city", "city": "city", "township": "town", "town": "town"}


def channel_proved_by_its_page(
    prover: PageProver,
    rejected: list[dict[str, Any]],
    *,
    jurisdiction_name: str,
    jurisdiction_type: str,
    state_code: str,
    website_url: str,
) -> dict[str, Any]:
    """The first refused right-name candidate whose own page shows it is this place's, or ``{}`` (#5162).

    A candidate it still refuses gets the page's reason. Raises ``PageRefused`` when YouTube stops answering.
    """
    kind = _KIND_OF_TYPE.get(jurisdiction_type)
    if kind is None:
        return {}
    for candidate in rejected:
        channel_id = str(candidate.get("channel_id") or "")
        if candidate.get("reason") != NEEDS_PROOF or not channel_id.startswith("UC"):
            continue
        title = str(candidate.get("channel_title") or "")
        ok, why, _page = prover.check(
            channel_id,
            name=jurisdiction_name,
            state_code=state_code,
            kind=kind,
            website_url=website_url,
            title=title,
            exact_title=names_only_the_government(title, jurisdiction_name, state_code, jurisdiction_type),
        )
        if ok:
            kept = {k: v for k, v in candidate.items() if k not in ("outcome", "reason")}
            return {**kept, "discovery_method": PAGE_PROOF_METHOD}
        candidate["reason"] = why
    return {}


def _as_utc(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        checked = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            checked = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=UTC)
    return checked.astimezone(UTC)


def site_check_is_fresh(value: Any, recheck_after_days: int, *, now: datetime | None = None) -> bool:
    """True when a website check is still inside the recheck window (#3693)."""
    days = max(0, int(recheck_after_days))
    if days <= 0 or value in (None, ""):
        return False
    checked = _as_utc(value)
    if checked is None:
        return False
    moment = _as_utc(now) if now is not None else datetime.now(UTC)
    if moment is None:
        return False
    return checked >= moment - timedelta(days=days)


async def _run_with_vpn_wait(
    what: str,
    work: Callable[[], Awaitable[_T]],
) -> _T:
    """Run an async discovery call; on VpnRequiredError wait for VPN and retry (#700)."""
    while True:
        try:
            return await work()
        except VpnRequiredError:
            stop_event = threading.Event()
            try:
                if wait_until_vpn_up is _DEFAULT_WAIT_UNTIL_VPN_UP:
                    await asyncio.to_thread(wait_until_vpn_up, what, stop_event=stop_event)
                else:
                    await asyncio.to_thread(wait_until_vpn_up, what)
            except BaseException:
                stop_event.set()
                raise


def needs_site_read(row: dict[str, Any], recheck_after_days: int) -> bool:
    """True when a place's website, or a channel its scraped row already lists, is still to be read (#5149)."""
    if row.get("scraped_youtube_channels"):
        return True
    has_website = bool(str(row.get("website_url") or "").strip())
    return has_website and not site_check_is_fresh(row.get("site_checked_at"), recheck_after_days)


def row_key(row: dict[str, Any]) -> str:
    return f"{row.get('entity')}:{row.get('jurisdiction_id')}:{row.get('geoid')}"


def pool_reads_site(row: dict[str, Any], recheck_after_days: int) -> bool:
    """True when the place's website will be read this run, so the pool can read it ahead (#4586)."""
    if row.get("scraped_youtube_channels"):
        return False
    url = str(row.get("website_url") or "").strip()
    if not url or is_malformed_website_url(url) or is_youtube_url(url):
        return False  # a youtube.com "website" is read in the loop, so youtube.com stays one request at a time
    return not site_check_is_fresh(row.get("site_checked_at"), recheck_after_days)


def reads_site_ahead(row: dict[str, Any], recheck_after_days: int) -> bool:
    """True when the shared pool reads the place's website, also for a place with a stored channel link (#5185).

    A stored link that is refused sends the place to its website. Read only then, one such site held up every place
    behind it for minutes.
    """
    return pool_reads_site({**row, "scraped_youtube_channels": []}, recheck_after_days)


async def discover_channels(
    rows: list[dict[str, Any]],
    state_code: str,
    *,
    skip_homepage_scrape: bool = False,
    on_checked: Callable[[dict[str, Any]], Any] | None = None,
    on_site_checked: Callable[[dict[str, Any]], Any] | None = None,
    on_found: Callable[[dict[str, Any], dict[str, Any]], bool] | None = None,
    recheck_after_days: int = DEFAULT_RECHECK_AFTER_DAYS,
    issues: DiscoverIssueStats | None = None,
    site_pool_size: int | None = DEFAULT_SITE_POOL,
    found_batch: FoundBatch | None = None,
    timer: DiscoverTimer | None = None,
    sites_only: bool = False,
    page_prover: PageProver | None = None,
    site_reads: SharedSiteReads[Any] | None = None,
    on_meeting_links: Callable[[dict[str, Any], list[tuple[str, str]]], Any] | None = None,
    has_platform_meetings: Callable[[str], bool] | None = None,
    key_pool: YouTubeKeyPool | None = None,
) -> list[dict[str, Any]]:
    """Search each jurisdiction for its channel.

    ``sites_only`` (#5149) reads websites and guessed handles and spends no YouTube search: a place left without a
    channel gets ``site_checked_at`` only, so the search phase picks it up. Places that need only the search are
    left out.

    ``site_reads`` (#5176) is a website pool the caller keeps open across states; without it this call opens its own.

    ``key_pool`` (#5664) is the run's one set of API keys. A pool remembers which keys are out of searches, so with a new
    one for each state every state asked YouTube again and was refused again.

    With ``page_prover`` (#5162), a right-name channel the gate refused only for want of a state is judged from its own
    page. When YouTube stops answering those reads, the place stays in the queue.

    Each place's own website is read first, and up to ``site_pool_size`` upcoming places' websites are read at once,
    one request at a time per host (#4586). A channel the website gives ends the place: no guessed handles and no
    API search. A ``website_url`` that can't be an address (street text, no dot in the host) is skipped unread.
    With ``found_batch``, a found channel waits for a batched load, and its checks are reported once it is loaded.

    ``on_checked(row)`` runs when the site check and the YouTube search are both done (#770).
    ``on_site_checked(row)`` runs when the website check finishes, including when the search
    is skipped (#3693). A fresh ``site_checked_at`` skips the website fetch and the guessed
    handles, which the same run tried before it, and still queues the search.
    ``on_found(row, result)`` runs as soon as a place's channel is known and returns True when the
    channel is stored. Until it is, neither check is reported, so a run that stops or a load that
    fails leaves the place in the queue instead of losing its channel (#4108).

    While every API key is out of searches, a place that needs nothing but the search is left for the
    end of ``rows``, and for the next run if the keys are still out then (#4108).
    """
    out: list[dict[str, Any]] = []
    # Passed only when set, so a caller's own discovery class need not know it.
    search_option: dict[str, Any] = {"skip_search": True} if sites_only else {}

    def _report(callback: Callable[[dict[str, Any]], Any] | None, row: dict[str, Any]) -> None:
        if callback is None:
            return
        try:
            callback(row)
        except Exception as exc:  # noqa: BLE001 - progress bookkeeping never stops discovery
            logger.warning("Discover progress not recorded for {}: {}", row.get("geoid"), exc)

    def report_checked(row: dict[str, Any]) -> None:
        _report(on_checked, row)

    def report_site_checked(row: dict[str, Any]) -> None:
        _report(on_site_checked, row)

    def channel_is_stored(row: dict[str, Any], result: dict[str, Any]) -> bool:
        """Hand a found channel over at once. True when there is none, or when it is stored (#4108)."""
        if on_found is None or not result.get("channel_id"):
            return True
        try:
            return bool(on_found(row, result))
        except Exception as exc:  # noqa: BLE001 - the place stays in the queue and the run continues
            logger.warning("Channel found for {} was not stored: {}", row.get("county_name"), exc)
            return False

    def needs_only_the_search(row: dict[str, Any]) -> bool:
        if row.get("scraped_youtube_channels"):
            return False
        has_website = bool(str(row.get("website_url") or "").strip()) and not skip_homepage_scrape
        return not has_website or site_check_is_fresh(row.get("site_checked_at"), recheck_after_days)

    def title_fallback(channel: dict[str, Any]) -> str:
        title = str(channel.get("channel_title") or "").strip()
        if title:
            return title
        url = str(channel.get("channel_url") or "").strip().rstrip("/")
        if url:
            return url.split("/")[-1]
        cid = str(channel.get("channel_id") or "").strip()
        return cid

    def summarize_candidates(channels: list[dict[str, Any]], limit: int = 3) -> str:
        parts: list[str] = []
        for channel in channels[:limit]:
            name = title_fallback(channel) or "(unknown)"
            method = str(channel.get("discovery_method") or "")
            videos = channel.get("video_count")
            latest = str(channel.get("latest_upload") or "")
            bits = [name]
            if method:
                bits.append(method)
            if videos not in (None, ""):
                bits.append(f"videos={videos}")
            if latest:
                bits.append(f"latest={latest}")
            parts.append(" | ".join(bits))
        return " || ".join(parts)

    def note_reject(jurisdiction_id: object, reason: str, count: int = 1) -> None:
        if issues is not None:
            issues.record_reject(jurisdiction_id, reason, count=count)

    timer = timer if timer is not None else DiscoverTimer()

    def wants_site_read(row: dict[str, Any]) -> bool:
        return not skip_homepage_scrape and pool_reads_site(row, recheck_after_days)

    async def flush_found_if_due() -> None:
        if found_batch is None or not found_batch.due():
            return
        before = found_batch.load_seconds
        # Off the event loop: website reads in flight keep going while the batch loads (#4586).
        await asyncio.to_thread(found_batch.flush)
        timer.add("load", found_batch.load_seconds - before)

    async with YouTubeChannelDiscovery() as discovery:
        if key_pool is not None:
            discovery.key_pool = key_pool
        if issues is not None and not discovery.key_pool.has_keys:
            issues.note_missing_api_key()

        read_site = getattr(discovery, "read_site", None)
        # ``site_pool_size=None`` sizes the pool from free resources and re-checks it every 50 places (#4684).
        sizer = SitePoolSizer(None if site_pool_size is None else int(site_pool_size))
        timer.pool_note = sizer.note
        own_pool: SiteReadPool[Any] | None = (
            SiteReadPool(read_site, size=sizer.size)
            if site_reads is None and callable(read_site) and sizer.size > 0
            else None
        )
        pool: SiteReadPool[Any] | SharedSiteReads[Any] | None = site_reads if site_reads is not None else own_pool
        if pool is not None:
            logger.info("Website reads at once: {}", sizer.note)
        upcoming = [r for r in rows if wants_site_read(r)] if own_pool is not None else []
        upcoming_at = 0
        taken: set[str] = set()

        def feed_pool() -> None:
            """Keep up to twice the pool size of upcoming places' website reads started (#4586)."""
            nonlocal upcoming_at
            if own_pool is None:
                return
            while own_pool.pending < own_pool.size * 2 and upcoming_at < len(upcoming):
                nxt = upcoming[upcoming_at]
                upcoming_at += 1
                key = row_key(nxt)
                if key not in taken:
                    own_pool.prefetch(key, str(nxt.get("website_url") or "").strip())

        async def resolve_channel_identity(channel: dict[str, Any], *, fallback_method: str) -> dict[str, Any]:
            """Resolve missing channel_id from channel_url for resilient downstream loading."""
            channel_id = str(channel.get("channel_id") or "").strip()
            if channel_id:
                return channel

            channel_url = str(channel.get("channel_url") or "").strip()
            if not channel_url:
                return channel

            method = str(channel.get("discovery_method") or "").strip() or fallback_method
            resolved = await discovery._check_channel_exists(channel_url, method)
            if not resolved:
                return channel

            merged = dict(channel)
            merged["channel_id"] = str(resolved.get("channel_id") or "").strip()
            merged["channel_url"] = str(resolved.get("channel_url") or channel_url).strip()
            merged["channel_title"] = str(channel.get("channel_title") or "").strip() or str(
                resolved.get("channel_title") or ""
            ).strip()
            for key in ("video_count", "subscriber_count", "view_count", "latest_upload", "policy_score"):
                if merged.get(key) in (None, ""):
                    merged[key] = resolved.get(key, "")
            if not str(merged.get("discovery_method") or "").strip():
                merged["discovery_method"] = method
            if merged.get("confidence") in (None, "") and resolved.get("confidence") not in (None, ""):
                merged["confidence"] = resolved.get("confidence")
            return merged

        left_for_search: list[dict[str, Any]] = []

        def searches_spent() -> bool:
            check = getattr(discovery, "searches_spent", None)
            return bool(check()) if callable(check) else False

        def places() -> Iterator[dict[str, Any]]:
            """``rows`` in order; a place that needs only the search waits while no key can search (#4108)."""
            for row in rows:
                if needs_only_the_search(row) and searches_spent():
                    left_for_search.append(row)
                else:
                    yield row
            waiting = list(left_for_search)
            left_for_search.clear()
            for row in waiting:
                if searches_spent():
                    left_for_search.append(row)
                else:
                    yield row

        total = len(rows)
        try:
            for idx, row in enumerate(places(), 1):
                county_name = str(row["county_name"]).strip()
                if not sites_only and has_platform_meetings is not None:
                    jid = str(row.get("jurisdiction_id") or "").strip()
                    if jid and has_platform_meetings(jid):
                        logger.info(
                            "Skipping YouTube search for {} ({}): platform already has recent meetings; marking checked (#5154)",
                            county_name,
                            jid,
                        )
                        report_checked(row)
                        if idx % 10 == 0 or idx == total:
                            logger.info("Progress: {}/{}", idx, total)
                        timer.place_done()
                        await flush_found_if_due()
                        continue
                raw_type = str(row.get("jurisdiction_type") or row.get("entity") or "county").strip().lower()
                if raw_type in ("municipality", "municipalities", "city", "cities"):
                    jtype = "municipality"
                elif raw_type in ("township", "townships", "town", "towns"):
                    jtype = "township"
                elif raw_type in ("school_district", "school_districts"):
                    jtype = "school_district"
                elif raw_type in ("special_district", "special_districts"):
                    jtype = "special_district"
                else:
                    jtype = "county"
                is_municipality = jtype != "county"
                raw_website = str(row.get("website_url") or "").strip()
                website = raw_website or None
                if skip_homepage_scrape:
                    website = None
                feed_pool()
                # Street text or a host with no dot can't be read: skip it without a request, and count it (#4586).
                malformed = bool(website) and is_malformed_website_url(raw_website)
                if malformed:
                    website = None
                    timer.malformed_urls += 1
                    note_reject(row.get("jurisdiction_id"), "malformed_website_url")
                    logger.info("Not reading {}'s website: {!r} isn't a web address", county_name, raw_website)

                rejected_scraped: list[dict[str, Any]] = []
                post_reject: tuple[str, str] | None = None
                scraped_top = choose_scraped_channel(
                    row.get("scraped_youtube_channels"),
                    jurisdiction_name=county_name,
                    jurisdiction_type=jtype,
                    state_code=state_code,
                    website_url=raw_website,
                    rejected_out=rejected_scraped,
                )
                record_probe = getattr(discovery, "_record_channel_probe", None)
                if callable(record_probe):
                    for probe in rejected_scraped:
                        record_probe(probe)
                if scraped_top:
                    scraped_top = await _run_with_vpn_wait(
                        f"discover {county_name}, {state_code}",
                        lambda st=scraped_top: resolve_channel_identity(
                            st,
                            fallback_method=str(st.get("discovery_method") or "").strip()
                            or "website_scrape",
                        ),
                    )
                    post_reject = _scraped_channel_rejection(
                        scraped_top,
                        jurisdiction_name=county_name,
                        jurisdiction_type=jtype,
                        state_code=state_code,
                        website_url=raw_website,
                    )
                    if post_reject is not None:
                        outcome, reason = post_reject
                        if callable(record_probe):
                            record_probe(
                                {
                                    "channel_url": str(scraped_top.get("channel_url") or ""),
                                    "checked_at": datetime.now(UTC).isoformat(),
                                    "discovery_method": str(scraped_top.get("discovery_method") or "pattern_match"),
                                    "outcome": outcome,
                                    "http_status": None,
                                    "reason": reason,
                                    "channel_id": scraped_top.get("channel_id"),
                                    "channel_title": str(scraped_top.get("channel_title") or "")[:500],
                                }
                            )
                        scraped_top = {}
                if scraped_top:
                    if pool is not None:
                        key = row_key(row)
                        taken.add(key)
                        # Drop any queued or finished read-ahead so an accepted stored link leaves no read unused (#5194).
                        if isinstance(pool, SharedSiteReads):
                            inner_pool = pool._pool
                            if inner_pool is not None and pool._loop is not None and not pool._loop.is_closed():
                                def _drop(k: str = key, ip: SiteReadPool[Any] = inner_pool, sp: SharedSiteReads[Any] = pool) -> None:
                                    sp._taken.add(k)
                                    task = ip._tasks.pop(k, None)
                                    if task is not None and not task.done():
                                        task.cancel()
                                    sp._feed()

                                pool._call(_drop)
                        elif isinstance(pool, SiteReadPool):
                            task = pool._tasks.pop(key, None)
                            if task is not None and not task.done():
                                task.cancel()
                    out.append(
                        {
                            "jurisdiction_id": row["jurisdiction_id"],
                            "county_name": county_name,
                            "jurisdiction_type": jtype,
                            "website_url": website or "",
                            "channel_id": scraped_top.get("channel_id", "") or "",
                            "channel_url": scraped_top.get("channel_url", "") or "",
                            "channel_title": title_fallback(scraped_top),
                            "video_count": scraped_top.get("video_count", "") or "",
                            "subscriber_count": scraped_top.get("subscriber_count", "") or "",
                            "view_count": scraped_top.get("view_count", "") or "",
                            "latest_upload": scraped_top.get("latest_upload", "") or "",
                            "policy_score": scraped_top.get("policy_score", "") or "",
                            "discovery_method": scraped_top.get("discovery_method", "website_scrape") or "website_scrape",
                            "candidate_count": len(row.get("scraped_youtube_channels") or []),
                            "top_candidates": summarize_candidates(row.get("scraped_youtube_channels") or [scraped_top]),
                            "source_priority": "scraped_official_website",
                            "scraped_discovered_at": row.get("scraped_discovered_at", "") or "",
                        }
                    )
                    if found_batch is not None and out[-1].get("channel_id"):
                        found_batch.add(row, out[-1], lambda r=row: report_checked(r))
                    elif channel_is_stored(row, out[-1]):
                        report_checked(row)
                    note_reject(row.get("jurisdiction_id"), "channel_gate:refused", len(rejected_scraped))
                    if idx % 10 == 0 or idx == total:
                        logger.info("Progress: {}/{}", idx, total)
                    if sizer.place_done(pool) is not None:
                        timer.pool_note = sizer.note
                    timer.place_done()
                    await flush_found_if_due()
                    continue

                reuse_site = bool(website) and site_check_is_fresh(
                    row.get("site_checked_at"), recheck_after_days
                )
                if reuse_site:
                    logger.info(
                        "Website and guessed handles already checked for {}; searching YouTube only",
                        county_name,
                    )
                skipped_before = int(getattr(discovery, "api_calls_skipped", 0) or 0)
                vidnav_before = int(getattr(discovery, "vidnav_searches_finished", 0) or 0)
                ytdlp_before = int(getattr(discovery, "ytdlp_searches_finished", 0) or 0)
                site_finished = False

                def own_channel(
                    channel: dict[str, Any], cn: str = county_name, jt: str = jtype, site_url: str = raw_website
                ) -> bool:
                    """A candidate this place keeps; the search ends at the first one (#4586)."""
                    return (
                        _searched_channel_rejection(
                            channel,
                            jurisdiction_name=cn,
                            jurisdiction_type=jt,
                            state_code=state_code,
                            website_url=site_url,
                        )
                        is None
                    )

                try:
                    site_read = None
                    if pool is not None and website and not reuse_site:
                        key = row_key(row)
                        taken.add(key)
                        waited = time.monotonic()
                        site_read = await _run_with_vpn_wait(
                            f"read {county_name}'s website, {state_code}",
                            lambda k=key, u=website: pool.get(k, u),
                        )
                        timer.add("site_wait", time.monotonic() - waited)
                        timer.add("site_read", float(getattr(site_read, "seconds", 0.0) or 0.0))
                        found_platform_links = list(getattr(site_read, "meeting_links", None) or [])
                        if found_platform_links and on_meeting_links is not None:
                            on_meeting_links(row, found_platform_links)
                    channels = await _run_with_vpn_wait(
                        f"discover {county_name}, {state_code}",
                        lambda cn=county_name, ws=website, muni=is_municipality, skip_site=reuse_site, sr=site_read: (
                            discovery.discover_channels(
                                city_name=cn if muni else None,
                                county_name=None if muni else cn,
                                state_code=state_code,
                                homepage_url=ws,
                                skip_website_scrape=skip_site,
                                # A guessed handle is only ever accepted with a website to check it against.
                                skip_handle_patterns=skip_site or not ws,
                                site=sr,
                                is_own_channel=own_channel,
                                **({"page_prover": page_prover} if page_prover is not None else {}),
                                **search_option,
                            )
                        ),
                    )
                    phases = getattr(discovery, "last_phase_seconds", None)
                    if isinstance(phases, dict):
                        timer.add_all(phases)
                    # A malformed address is a finished website check too: a rerun needs only the search (#4586).
                    site_finished = (bool(website) and not reuse_site) or malformed
                except VpnRequiredError:
                    note_reject(row.get("jurisdiction_id"), "vpn_wait_exhausted")
                    raise
                except Exception as exc:  # noqa: BLE001 - a failed place is counted and the run continues
                    reason = "homepage_timeout" if is_homepage_timeout(exc) else f"discovery_error:{type(exc).__name__}"
                    note_reject(row.get("jurisdiction_id"), reason)
                    logger.warning("Discovery failed for {}: {}", county_name, exc)
                    channels = []

                rejected_search: list[dict[str, Any]] = []
                top = choose_searched_channel(
                    channels,
                    jurisdiction_name=county_name,
                    jurisdiction_type=jtype,
                    state_code=state_code,
                    website_url=raw_website,
                    rejected_out=rejected_search,
                )
                proof_cut_short = False
                if rejected_search and not top and page_prover is not None:
                    try:
                        top = await _run_with_vpn_wait(
                            f"read a channel page for {county_name}, {state_code}",
                            lambda rej=rejected_search, cn=county_name, jt=jtype, site_url=raw_website: (
                                asyncio.to_thread(
                                    channel_proved_by_its_page,
                                    page_prover,
                                    rej,
                                    jurisdiction_name=cn,
                                    jurisdiction_type=jt,
                                    state_code=state_code,
                                    website_url=site_url,
                                )
                            ),
                        )
                    except PageRefused as exc:
                        logger.warning("Channel page not read for {}; it stays in the queue: {}", county_name, exc)
                        proof_cut_short = True
                    if top:
                        rejected_search = [c for c in rejected_search if c.get("channel_id") != top.get("channel_id")]
                if rejected_search and not top:
                    logger.info(
                        "No channel kept for {}: {} candidate(s) not shown to be its own", county_name, len(rejected_search)
                    )
                gate_refused = len(rejected_scraped) + len(rejected_search) + (1 if post_reject is not None else 0)
                note_reject(row.get("jurisdiction_id"), "channel_gate:refused", gate_refused)
                if top:
                    top = await _run_with_vpn_wait(
                        f"discover {county_name}, {state_code}",
                        lambda t=top: resolve_channel_identity(
                            t,
                            fallback_method=str(t.get("discovery_method") or "").strip()
                            or "fallback_discovery",
                        ),
                    )
                out.append(
                    {
                        "jurisdiction_id": row["jurisdiction_id"],
                        "county_name": county_name,
                        "jurisdiction_type": jtype,
                        "website_url": website or "",
                        "channel_id": top.get("channel_id", "") or "",
                        "channel_url": top.get("channel_url", "") or "",
                        "channel_title": title_fallback(top),
                        "video_count": top.get("video_count", "") or "",
                        "subscriber_count": top.get("subscriber_count", "") or "",
                        "view_count": top.get("view_count", "") or "",
                        "latest_upload": top.get("latest_upload", "") or "",
                        "policy_score": top.get("policy_score", "") or "",
                        "discovery_method": top.get("discovery_method", "") or "",
                        "candidate_count": len(channels),
                        "top_candidates": summarize_candidates(channels),
                        "rejected_candidates": " || ".join(
                            f"{title_fallback(c)} | {c['reason']}" for c in rejected_search[:5]
                        ),
                        "source_priority": "fallback_discovery",
                        "scraped_discovered_at": row.get("scraped_discovered_at", "") or "",
                    }
                )
                quota_skipped = int(getattr(discovery, "api_calls_skipped", 0) or 0) > skipped_before
                # #5051, #5447: a VidNavigator or yt-dlp search that answered is a finished search, so a Google quota
                # skip alone no longer sends the place back to the queue.
                vidnav_searched = int(getattr(discovery, "vidnav_searches_finished", 0) or 0) > vidnav_before
                ytdlp_searched = int(getattr(discovery, "ytdlp_searches_finished", 0) or 0) > ytdlp_before
                fallback_searched = vidnav_searched or ytdlp_searched
                if quota_skipped and not fallback_searched:
                    note_reject(row.get("jurisdiction_id"), "quotaExceeded")
                if found_batch is not None and out[-1].get("channel_id"):
                    # Stamped once the batch holding it is loaded; a stop before that repeats the place (#4108).
                    def after_load(r: dict[str, Any] = row, sf: bool = site_finished) -> None:
                        if sf:
                            report_site_checked(r)
                        report_checked(r)

                    found_batch.add(row, out[-1], after_load)
                else:
                    stored = channel_is_stored(row, out[-1])
                    if site_finished and stored:
                        # The website and guessed handles are done: a rerun needs only the search (#3693, #4586).
                        report_site_checked(row)
                    if sites_only and not out[-1].get("channel_id"):
                        pass  # the search phase still has this place to do
                    elif quota_skipped and not top and not fallback_searched:
                        # Every API key was out of quota: the search did not run, so leave channel_checked_at unset
                        # and the next run (after the reset) tries the search again (#3563). The website check, when
                        # it finished, is already on site_checked_at so the restart skips that fetch (#3693).
                        logger.warning(
                            "Not marking {} as channel-checked: its YouTube API search was skipped (quota)",
                            county_name,
                        )
                    elif stored and not proof_cut_short:
                        report_checked(row)
                if idx % 10 == 0 or idx == total:
                    logger.info("Progress: {}/{}", idx, total)
                if sizer.place_done(pool) is not None:
                    timer.pool_note = sizer.note
                timer.place_done()
                await flush_found_if_due()

            if left_for_search:
                for row in left_for_search:
                    note_reject(row.get("jurisdiction_id"), "quotaExceeded")
                logger.info(
                    "Left {} place(s) in {} for the next run: they need only the YouTube search, and no key can search now",
                    len(left_for_search),
                    state_code,
                )
        finally:
            if own_pool is not None:
                await own_pool.close()
    return out


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "jurisdiction_id",
        "county_name",
        "jurisdiction_type",
        "website_url",
        "channel_id",
        "channel_url",
        "channel_title",
        "video_count",
        "subscriber_count",
        "view_count",
        "latest_upload",
        "policy_score",
        "discovery_method",
        "candidate_count",
        "top_candidates",
        "rejected_candidates",
        "source_priority",
        "scraped_discovered_at",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def _state_output_path(output: str, state_code: str, multi: bool) -> Path:
    """Resolve the CSV path for a state. For multi-state runs, insert the state
    code before the suffix (``cands.csv`` -> ``cands_GA.csv``) so states don't
    overwrite each other."""
    base = Path(output).expanduser().resolve()
    if not multi:
        return base
    return base.with_name(f"{base.stem}_{state_code}{base.suffix}")


def load_candidates_for_state(
    csv_path: Path,
    state_code: str,
    *,
    python: str,
    max_videos: int = DEFAULT_MAX_VIDEOS,
    min_duration_seconds: int = 120,
    jurisdiction_type: str = "county",
    days: int = DEFAULT_DAYS,
    results_path: Path | None = None,
) -> int:
    """Load a state's candidate CSV into bronze; return subprocess exit code.

    With ``results_path``, the loader loads every row in its one process (``--in-process``, #4586) and writes the
    jurisdiction ids it loaded there as JSON.
    """
    if not _LOAD_SCRIPT.is_file():
        logger.error("Load script missing: {}", _LOAD_SCRIPT)
        return 2
    if not csv_path.is_file():
        logger.warning("No CSV to load for {}: {}", state_code, csv_path)
        return 0
    argv = [
        python,
        str(_LOAD_SCRIPT),
        "--input",
        str(csv_path),
        "--state",
        state_code,
        "--jurisdiction-type",
        jurisdiction_type,
        "--max-videos",
        str(max_videos),
        "--min-duration-seconds",
        str(min_duration_seconds),
        "--days",
        str(max(0, int(days))),
        "--python",
        python,
    ]
    if results_path is not None:
        argv += ["--in-process", "--results", str(results_path)]
    logger.info("Loading candidates for {} from {}", state_code, csv_path)
    return subprocess.run(argv, check=False, cwd=str(_REPO_ROOT)).returncode


def places_with_known_channel(conn: Any) -> frozenset[str]:
    """Places whose channel we hold in the catalog, so a search for them finds nothing new (#5680).

    The queue only sees ``int_events_channels`` and the place's scraped row. ``catalog_only_channel_rows`` has the rest:
    channels tied to exactly one place, not junk and not a guessed name. The nightly new-video pass reads them (#5660).
    When the catalog can't be read, nothing is left out: a wasted search is better than a missed place.
    """
    from psycopg2.extras import RealDictCursor

    from scrapers.youtube.catalog_channels import catalog_only_channel_rows

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            return frozenset(str(r["jurisdiction_id"]) for r in catalog_only_channel_rows(cur) if r["jurisdiction_id"])
    except Exception as exc:  # noqa: BLE001 - the run goes on without the shortcut
        logger.warning("Could not read the channel catalog; places in it are searched as before: {}", exc)
        conn.rollback()
        return frozenset()


def read_loaded_ids(path: Path) -> set[str] | None:
    """Jurisdiction ids the in-process loader wrote to ``path`` (#4586); ``None`` when it wrote nothing readable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ids = data.get("loaded") if isinstance(data, dict) else data
    if not isinstance(ids, list):
        return None
    return {str(i) for i in ids if str(i or "").strip()}


def open_site_reads(
    rows: list[dict[str, Any]], *, site_pool: int | None, recheck_after_days: int
) -> SharedSiteReads[Any] | None:
    """A website pool over every state's places, already reading the first ones; ``None`` when none need a read (#5176)."""
    reads = [
        (row_key(r), str(r.get("website_url") or "").strip()) for r in rows if reads_site_ahead(r, recheck_after_days)
    ]
    if not reads:
        return None
    sizer = SitePoolSizer(site_pool)
    shared: SharedSiteReads[Any] = SharedSiteReads(YouTubeChannelDiscovery, size=sizer.size)
    shared.queue(reads)
    logger.info("Reading {:,} websites across all states, {} at once", len(reads), sizer.size)
    return shared


ARRIVALS_AT_ONCE = 12  # places worth starting a round for; a round starts sooner once a few seconds have passed


def as_websites_arrive(
    rows_of: dict[int, list[dict[str, Any]]], site_reads: SharedSiteReads[Any], recheck_after_days: int
) -> Iterator[tuple[int, list[dict[str, Any]]]]:
    """``(step, places)`` as their websites finish, so a slow site holds up only its own place (#5176).

    Places with no website to wait for go first. Every place comes once.
    """
    waiting: dict[str, tuple[int, dict[str, Any]]] = {}
    for n, rows in rows_of.items():
        now = [r for r in rows if not reads_site_ahead(r, recheck_after_days)]
        if now:
            yield n, now
        waiting.update({row_key(r): (n, r) for r in rows if reads_site_ahead(r, recheck_after_days)})
    while waiting:
        keys = site_reads.wait_ready(at_least=min(ARRIVALS_AT_ONCE, len(waiting)))
        if not keys and not site_reads.running:
            raise RuntimeError(f"the website reader stopped with {len(waiting)} place(s) left; they stay in the queue")
        arrived: dict[int, list[dict[str, Any]]] = {}
        for key in keys:
            if key in waiting:
                n, row = waiting.pop(key)
                arrived.setdefault(n, []).append(row)
        for n in sorted(arrived):
            yield n, best_first(arrived[n])


def places_to_check(
    state_code: str,
    db_url: str,
    *,
    entities: Iterable[str] = DEFAULT_ENTITIES,
    data_center_jids: frozenset[str] | None = None,
    recheck_after_days: int = DEFAULT_RECHECK_AFTER_DAYS,
    launch: str | None = None,
    launch_min_population: int = DEFAULT_LAUNCH_MIN_POPULATION,
    offload_leased_hosts: frozenset[str] | None = None,
    skip_jids: frozenset[str] = frozenset(),
    band: tuple[int, int | None] | None = None,
    sites_only: bool = False,
) -> list[dict[str, Any]]:
    """One state's places still to check, best first; the options are :func:`discover_one_state`'s."""
    entity_list = parse_entities(entities)
    missing: list[dict[str, Any]] = []
    for entity in entity_list:
        entity_rows = fetch_missing_jurisdictions(
            db_url,
            state_code,
            entity=entity,
            data_center_jids=data_center_jids,
            recheck_after_days=recheck_after_days,
            launch=launch,
            launch_min_population=launch_min_population,
            **({"band": band} if band is not None else {}),
        )
        scope = f" ({'launch set' if launch == 'only' else 'outside the launch set'})" if launch else ""
        if skip_jids:
            entity_rows = [r for r in entity_rows if str(r.get("jurisdiction_id") or "") not in skip_jids]
        logger.info("Missing {} mappings in {}{}: {}", entity, state_code, scope, len(entity_rows))
        missing.extend(entity_rows)
    missing = best_first(missing)
    if sites_only:
        missing = [r for r in missing if needs_site_read(r, recheck_after_days)]
    if offload_leased_hosts:
        from scrapers.youtube.discover_offload import is_youtube_url, site_host

        kept: list[dict[str, Any]] = []
        skipped_leased = 0
        for row in missing:
            url = str(row.get("website_url") or "").strip()
            host = site_host(url) if url and not is_youtube_url(url) else ""
            if host and host in offload_leased_hosts:
                skipped_leased += 1
                continue
            kept.append(row)
        if skipped_leased:
            logger.info(
                "Skipped {} place(s) in {}: host currently leased to Azure offload (#4687)",
                skipped_leased,
                state_code,
            )
        missing = kept
    return missing


STOP_LOAD_SECONDS = 30.0  # after a stop, start no loader later than this


class WebsitePhase:
    """What one state's rounds share while a website pool is open across states (#5176).

    Places come as their websites arrive, so a state is worked in several rounds. Found channels wait here for a full
    batch rather than starting a loader process every round, and each state's CSV keeps every round's rows.
    """

    def __init__(self) -> None:
        self.conn: Any = None
        self.batches: dict[str, FoundBatch] = {}
        self.results: dict[str, list[dict[str, Any]]] = {}
        self.stopping = False

    def flush_due(self) -> None:
        """Load batches that are full or have waited long enough, also of states with no place in this round."""
        for batch in self.batches.values():
            batch.flush_if_due()

    def finish(self) -> None:
        """Load everything still waiting, stamp it, then close the connection the stamps use.

        After a stop no new load starts once ``STOP_LOAD_SECONDS`` have passed; what is left stays in the queue.
        """
        started = time.monotonic()
        try:
            for state_code, batch in self.batches.items():
                if self.stopping and time.monotonic() - started >= STOP_LOAD_SECONDS:
                    left = sum(len(b) for b in self.batches.values())
                    logger.warning("Stopping: {} found channel(s) not loaded; their places stay in the queue", left)
                    break
                if len(batch):
                    logger.info("Loading the last {} found channel(s) for {}", len(batch), state_code)
                    batch.flush()
        finally:
            if self.conn is not None:
                self.conn.close()


def run_platform_links_before_search(
    links: list[dict[str, Any]],
    *,
    dsn: str | None = None,
    apply: bool = True,
) -> dict[str, Any]:
    """Read meeting platform links recorded during a band's website read before its YouTube searches (#5154)."""
    if not links:
        return {"portals": 0, "meetings": 0}
    if not apply:
        logger.info(
            "Skipping read of {} discovered meeting platform link(s): --load is off (#5154)",
            len(links),
        )
        return {"portals": 0, "meetings": 0, "skipped": True}
    from scrapers.meeting_pages import find

    try:
        summary = find.read_discovered_platform_links(links, dsn=dsn, apply=apply)
        logger.info(
            "Read {} discovered meeting platform link(s) before YouTube search (#5154): {}",
            len(links),
            summary,
        )
        return summary
    except Exception as exc:  # noqa: BLE001 - platform reader failure must never stop YouTube discovery
        logger.warning("Could not read discovered meeting platform links before search: {}", exc)
        return {"portals": 0, "meetings": 0, "error": str(exc)}


def discover_one_state(
    state_code: str,
    db_url: str,
    *,
    output: str,
    multi: bool,
    skip_homepage_scrape: bool,
    data_center_jids: frozenset[str] | None = None,
    load: bool = False,
    python: str | None = None,
    max_videos: int = DEFAULT_MAX_VIDEOS,
    min_duration_seconds: int = 120,
    recheck_after_days: int = DEFAULT_RECHECK_AFTER_DAYS,
    entities: Iterable[str] = DEFAULT_ENTITIES,
    days: int = DEFAULT_DAYS,
    launch: str | None = None,
    launch_min_population: int = DEFAULT_LAUNCH_MIN_POPULATION,
    issues: DiscoverIssueStats | None = None,
    site_pool_size: int | None = DEFAULT_SITE_POOL,
    load_batch_size: int = DEFAULT_LOAD_BATCH_ROWS,
    load_batch_seconds: float = DEFAULT_LOAD_BATCH_SECONDS,
    timer: DiscoverTimer | None = None,
    offload_leased_hosts: frozenset[str] | None = None,
    skip_jids: frozenset[str] = frozenset(),
    band: tuple[int, int | None] | None = None,
    sites_only: bool = False,
    page_prover: PageProver | None = None,
    rows: list[dict[str, Any]] | None = None,
    site_reads: SharedSiteReads[Any] | None = None,
    phase: WebsitePhase | None = None,
    platform_links_out: list[dict[str, Any]] | None = None,
    key_pool: YouTubeKeyPool | None = None,
) -> int:
    """Discover candidate channels for one state across ``entities``; returns # rows with a channel.

    When ``load`` is true, found channels are cataloged in batches of ``load_batch_size`` (or after
    ``load_batch_seconds``, at the end of the state, and on exit), and a place is marked checked only after
    its channel is loaded, so a run that stops keeps every channel it found (#740, #4108, #4586). Without
    ``load``, a place with a channel stays in the queue until something loads the CSV; the loader marks it checked.
    Places come best first across the state's entity types (#4586).
    ``launch`` limits the run to the launch set (``"only"``) or the rest (``"exclude"``) (#3563).
    ``issues``, when set, collects operator blocks and noise for the run summary (#710).
    ``skip_jids`` are never searched: found for launch another way (recent meetings, #5051), or a known channel (#5680).
    ``band`` keeps places in a population range and ``sites_only`` spends no YouTube search (#5149).
    ``rows`` are the state's places when the caller already has them, and ``site_reads`` its open website pool (#5176).
    With ``phase``, this is one of the state's rounds: the caller loads what is still waiting with ``phase.finish()``.
    """
    if issues is not None:
        issues.note_state(state_code)
    entity_list = parse_entities(entities)
    missing = (
        rows
        if rows is not None
        else places_to_check(
            state_code,
            db_url,
            entities=entity_list,
            data_center_jids=data_center_jids,
            recheck_after_days=recheck_after_days,
            launch=launch,
            launch_min_population=launch_min_population,
            offload_leased_hosts=offload_leased_hosts,
            skip_jids=skip_jids,
            band=band,
            sites_only=sites_only,
        )
    )
    if not missing:
        logger.success("{}: no place left to check in this pass", state_code)
        return 0

    # Stamp each jurisdiction as it is tried, so Discover's Last activity moves during the run (#770, #1593).
    progress_conn = phase.conn if phase is not None else None
    if progress_conn is None or progress_conn.closed:
        progress_conn = None
        try:
            progress_conn = psycopg2.connect(db_url)
        except Exception as exc:  # noqa: BLE001 - discovery still runs; only the clock lags
            logger.warning("Discover progress connection failed ({}); Last activity will lag", exc)
        if phase is not None:
            phase.conn = progress_conn

    def stamp_conn() -> Any:
        # A later round may have reconnected since this place was found.
        return phase.conn if phase is not None else progress_conn

    def on_checked(row: dict[str, Any]) -> None:
        if stamp_conn() is not None:
            stamp_channel_checked(
                stamp_conn(),
                state_code=state_code,
                geoid=str(row.get("geoid") or ""),
                entity=str(row.get("entity") or "counties"),
            )

    def on_site_checked(row: dict[str, Any]) -> None:
        if stamp_conn() is not None:
            stamp_site_checked(
                stamp_conn(),
                state_code=state_code,
                geoid=str(row.get("geoid") or ""),
                entity=str(row.get("entity") or "counties"),
            )

    out_path = _state_output_path(output, state_code, multi)
    default_jtype = _ENTITY_SPEC[entity_list[0]][0] if len(entity_list) == 1 else "county"

    def load_batch(results: list[dict[str, Any]]) -> bool | set[str]:
        """One loader process for a batch of found channels; the ids it loaded (#4586)."""
        batch_path = out_path.with_name(f"{out_path.stem}_found{out_path.suffix}")
        done_path = out_path.with_name(f"{out_path.stem}_found_loaded.json")
        write_csv(batch_path, results)
        done_path.unlink(missing_ok=True)
        ec = load_candidates_for_state(
            batch_path,
            state_code,
            python=python or sys.executable,
            max_videos=max_videos,
            min_duration_seconds=min_duration_seconds,
            jurisdiction_type=default_jtype,
            days=days,
            results_path=done_path,
        )
        loaded = read_loaded_ids(done_path)
        if loaded is None:
            if ec != 0:
                logger.warning("Load of {} found channel(s) exited {}", len(results), ec)
            return ec == 0
        if ec != 0:
            logger.warning("Load of {} found channel(s) exited {}; {} loaded", len(results), ec, len(loaded))
        return loaded

    found_batch = (
        FoundBatch(load_batch, max_rows=load_batch_size, max_wait_seconds=load_batch_seconds) if load else None
    )
    if phase is not None and found_batch is not None:
        found_batch = phase.batches.setdefault(state_code, found_batch)

    def on_found(_row: dict[str, Any], _result: dict[str, Any]) -> bool:
        # Without --load a found channel waits in the CSV for its loader, which marks the place checked.
        return False

    def on_meeting_links(row: dict[str, Any], links: list[tuple[str, str]]) -> None:
        if progress_conn is None or not links:
            return
        jid = str(row.get("jurisdiction_id") or "").strip()
        site_url = str(row.get("website_url") or "").strip()
        if not jid or not site_url:
            return
        if platform_links_out is not None:
            for platform, url in links:
                if platform and url:
                    platform_links_out.append(
                        {
                            "jurisdiction_id": jid,
                            "state_code": state_code,
                            "platform": platform,
                            "url": url,
                        }
                    )
        try:
            from scrapers.meeting_pages.find import record_meeting_links_from_site_read

            saved = record_meeting_links_from_site_read(progress_conn, jid, site_url, links)
            if saved:
                logger.info("Recorded {} meeting platform link(s) for {}", saved, row.get("county_name") or jid)
        except Exception as exc:  # noqa: BLE001 - never stop Discover because a platform link write failed
            logger.warning("Could not record meeting platform links for {}: {}", jid, exc)
            try:
                progress_conn.rollback()
            except Exception as rb_exc:  # noqa: BLE001 - best-effort rollback
                logger.debug("Could not roll back after meeting platform link write failure for {}: {}", jid, rb_exc)

    def has_platform_meetings(jid: str) -> bool:
        conn = stamp_conn()
        if conn is None or not jid:
            return False
        try:
            from scrapers.meeting_pages.find import has_recent_platform_meetings

            return has_recent_platform_meetings(conn, jid)
        except Exception as exc:  # noqa: BLE001 - never stop Discover because a platform check failed
            logger.warning("Could not check recent platform meetings for {}: {}", jid, exc)
            try:
                conn.rollback()
            except Exception as rb_exc:  # noqa: BLE001 - best-effort rollback
                logger.debug("Could not roll back after platform meeting check failure for {}: {}", jid, rb_exc)
            return False

    try:
        results = asyncio.run(
            discover_channels(
                missing,
                state_code,
                skip_homepage_scrape=skip_homepage_scrape,
                on_checked=on_checked,
                on_site_checked=on_site_checked,
                on_found=on_found,
                on_meeting_links=on_meeting_links,
                has_platform_meetings=has_platform_meetings if not sites_only else None,
                recheck_after_days=recheck_after_days,
                issues=issues,
                site_pool_size=site_pool_size,
                found_batch=found_batch,
                timer=timer,
                **({"sites_only": True} if sites_only else {}),
                **({"page_prover": page_prover} if page_prover is not None else {}),
                **({"site_reads": site_reads} if site_reads is not None else {}),
                **({"key_pool": key_pool} if key_pool is not None else {}),
            )
        )
    finally:
        try:
            if phase is None and found_batch is not None and len(found_batch):
                # The end of the state, or a stop: load what was found, then stamp it (#4108, #4586).
                logger.info("Loading the last {} found channel(s) for {}", len(found_batch), state_code)
                found_batch.flush()
        finally:
            if phase is None and progress_conn is not None:
                progress_conn.close()
    if phase is not None:
        results = phase.results.setdefault(state_code, []) + results
        phase.results[state_code] = results
    write_csv(out_path, results)

    with_channel = sum(1 for r in results if r.get("channel_id"))
    logger.success(
        "Wrote {} rows to {} ({} with candidate channel_id)",
        len(results),
        out_path,
        with_channel,
    )
    return with_channel


def install_stop_handler() -> None:
    """Make SIGTERM (the dashboard's Stop) raise ``KeyboardInterrupt``, like Ctrl-C (#4586).

    Without it Python exits at once on SIGTERM and the ``finally`` that loads the waiting batch never runs, so up to
    ``--load-batch-size`` found channels would be searched again next run. With it, ``asyncio.run`` cancels the
    search, the site pool closes, and :func:`discover_one_state` loads and stamps the batch before the run ends. A
    loader child in the same process group gets the SIGTERM too; its batch reports nothing loaded and those places
    stay queued (#4108).
    """
    signal.signal(signal.SIGTERM, signal.default_int_handler)


@exit_if_vpn_off
def main() -> int:
    from core_lib.redact import install_log_redaction

    install_log_redaction()  # no credential in any log line of this run (#882)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", default="GA", help="Two-letter state code (default: GA)")
    p.add_argument(
        "--states",
        default="",
        help="Comma-separated state codes to sweep (e.g. AL,GA,IN). Overrides --state.",
    )
    p.add_argument(
        "--skip-homepage-scrape",
        action="store_true",
        help="Skip website scraping and guessed handles (each is checked against the website); YouTube API only",
    )
    p.add_argument(
        "--output",
        default="/tmp/ga_channel_candidates.csv",
        help="Output CSV path (per-state suffix added when sweeping multiple states)",
    )
    p.add_argument("--database-url", default="", help="Postgres URL override")
    p.add_argument(
        "--target",
        choices=("dev", "prod"),
        default="dev",
        help="Database target: dev (default) or prod (explicit opt-in)",
    )
    p.add_argument(
        "--cohort",
        default="",
        help=(
            "Launch cohort: data_centers restricts to data-center jurisdictions, large_cities to cities of "
            "100,000+ people (#5051)"
        ),
    )
    p.add_argument(
        "--load",
        action="store_true",
        help=(
            "Load each channel into bronze as soon as it is found "
            "(updates Discover last activity as loads land; #740, #4108)"
        ),
    )
    p.add_argument(
        "--max-videos",
        type=int,
        default=DEFAULT_MAX_VIDEOS,
        help=f"When --load, most recent videos per channel cataloged (default: {DEFAULT_MAX_VIDEOS}; #3563)",
    )
    p.add_argument(
        "--days",
        type=int,
        default=DEFAULT_DAYS,
        help=f"When --load, only videos from the last N days (default: {DEFAULT_DAYS}; 0 = no date limit; #3563)",
    )
    p.add_argument(
        "--order",
        choices=ORDER_CHOICES,
        default="checked",
        help=(
            "checked (default): each state in turn, never-checked first, then oldest check. "
            "launch-first: the launch set (counties and cities of --launch-min-population+) in every state first, "
            "then everything else (#3563). "
            "largest-first: the biggest places in every state first, by population band, reading every website in a "
            "band before spending a YouTube search on it (#5149)"
        ),
    )
    p.add_argument(
        "--min-population",
        type=int,
        default=0,
        help=(
            "With --order largest-first, restrict YouTube searches to places of at least this many people "
            "(default: 0 = none skipped). School and special districts have no population, so they get no "
            "YouTube search under a floor (#5149)"
        ),
    )
    p.add_argument(
        "--tail-sites-only",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "With --order largest-first and --min-population > 0 (and no --cohort), continue after the "
            "min-population bands finish with free website-only passes for places under the floor, school "
            "districts, and special districts until 10 minutes before midnight Pacific (default: enabled; "
            "--no-tail-sites-only disables; #5455)"
        ),
    )
    p.add_argument(
        "--launch-only",
        action="store_true",
        help="Search only the launch set (counties and cities of --launch-min-population+) (#3563)",
    )
    p.add_argument(
        "--launch-min-population",
        type=int,
        default=DEFAULT_LAUNCH_MIN_POPULATION,
        help=f"City population that puts a city in the launch set (default: {DEFAULT_LAUNCH_MIN_POPULATION:,})",
    )
    p.add_argument(
        "--min-duration-seconds",
        type=int,
        default=120,
        help="When --load, skip videos shorter than this (default: 120)",
    )
    p.add_argument(
        "--entities",
        default=",".join(DEFAULT_ENTITIES),
        help=(
            "Comma-separated entity types to search: counties, cities (or municipalities), townships, school_districts, "
            "special_districts. Special districts are searched in a final pass, after every state's other types "
            f"(default: {','.join(DEFAULT_ENTITIES)}; #1593, #3072, #4557)"
        ),
    )
    p.add_argument(
        "--recheck-after-days",
        type=int,
        default=DEFAULT_RECHECK_AFTER_DAYS,
        help=(
            "Skip jurisdictions a Discover run already searched within this many days "
            f"(default: {DEFAULT_RECHECK_AFTER_DAYS}; 0 = search every jurisdiction still missing a channel)"
        ),
    )
    p.add_argument(
        "--site-pool",
        type=parse_site_pool,
        default=None,
        help=(
            "Websites read at once, never more than one request at a time per host: auto (default) sizes it from "
            "the machine's free cores and memory and re-checks every 50 places (#4684); a number fixes it "
            "(0 = one place at a time, as before #4586)"
        ),
    )
    p.add_argument(
        "--load-batch-size",
        type=int,
        default=DEFAULT_LOAD_BATCH_ROWS,
        help=f"When --load, found channels loaded per loader call (default: {DEFAULT_LOAD_BATCH_ROWS}; #4586)",
    )
    p.add_argument(
        "--load-batch-seconds",
        type=float,
        default=DEFAULT_LOAD_BATCH_SECONDS,
        help=(
            "When --load, the longest a found channel waits for its batch, so the dashboard clock keeps moving "
            f"(default: {DEFAULT_LOAD_BATCH_SECONDS:.0f}; #4586)"
        ),
    )
    p.add_argument(
        "--offload-todo",
        action="append",
        default=[],
        help=(
            "Path(s) to active Azure offload todo/<batch>.jsonl file(s) (#4687). "
            "Places whose website host has an unexpired lease are skipped locally so both machines never read the same host."
        ),
    )
    args = p.parse_args()

    try:
        entities = parse_entities(args.entities)
    except ValueError as exc:
        logger.error("{}", exc)
        return 2

    wait_until_vpn_up("discover startup")

    from core_lib.db import dsn_host

    try:
        db_url = resolve_database_url(args.database_url, target=args.target)
    except (RuntimeError, ValueError) as exc:
        logger.error("{}", exc)
        return 2
    logger.info("Target database ({}): {}", args.target, dsn_host(db_url))

    cohort = (args.cohort or "").strip().lower()
    data_center_jids: frozenset[str] | None = None
    from api.batch_jobs.held_places import recent_meeting_jurisdiction_ids

    with psycopg2.connect(db_url) as conn:
        # #5051: a place with meetings on 2+ dates in the last 45 days, from any source we hold (archive.org
        # included), is found for launch and isn't searched.
        recent_jids = frozenset(recent_meeting_jurisdiction_ids(conn))
        page_prover = PageProver(
            NameIndex.load(conn), PageStore(_REPO_ROOT / "data" / "cache" / PAGES_FILE)
        )
        if cohort in ("data_centers", "large_cities"):
            from api.batch_jobs.cohorts import cohort_jurisdiction_ids

            data_center_jids = frozenset(cohort_jurisdiction_ids(cohort, conn) or ())
        # A cohort run looks for recent meetings, and there a channel on file can be the wrong one (#5079).
        known_jids = frozenset() if cohort else places_with_known_channel(conn)
    logger.info("Places with meetings on 2+ dates in the last 45 days, not searched: {:,}", len(recent_jids))
    if known_jids:
        logger.info("Places whose channel is already in our catalog, not searched: {:,}", len(known_jids))
    skip_jids = recent_jids | known_jids
    if cohort in ("data_centers", "large_cities"):
        if not data_center_jids:
            logger.warning("{} cohort: no jurisdiction ids in warehouse", cohort)
            return 0
        data_center_jids = data_center_jids - recent_jids
        if not data_center_jids:
            logger.success("{} cohort: every place already has recent meetings", cohort)
            return 0

    if args.states.strip():
        states = [s.strip().upper() for s in args.states.split(",") if s.strip()]
    else:
        states = [args.state.strip().upper()]

    offload_leased_hosts: frozenset[str] = frozenset()
    if args.offload_todo:
        from scrapers.youtube.discover_offload import load_active_leased_hosts

        offload_leased_hosts = load_active_leased_hosts(args.offload_todo)
        logger.info(
            "Loaded {} active Azure offload host lease(s) from {} batch file(s) (#4687)",
            len(offload_leased_hosts),
            len(args.offload_todo),
        )

    multi = len(states) > 1
    issues = DiscoverIssueStats()
    action_dir = _REPO_ROOT / "data" / "cache" / "batch_jobs"
    action_stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    issues.enable_autosave(action_dir, action_stamp)
    timer = DiscoverTimer()
    key_pool = YouTubeKeyPool.from_env()
    install_stop_handler()

    def rows_for(step: DiscoverPass) -> list[dict[str, Any]]:
        return places_to_check(
            step.state_code,
            db_url,
            entities=step.entities,
            data_center_jids=data_center_jids,
            recheck_after_days=int(args.recheck_after_days),
            launch=step.launch,
            launch_min_population=int(args.launch_min_population),
            offload_leased_hosts=offload_leased_hosts or None,
            skip_jids=skip_jids,
            band=step.band,
            sites_only=step.sites_only,
        )

    def run_step(
        step: DiscoverPass,
        rows: list[dict[str, Any]] | None,
        site_reads: SharedSiteReads[Any] | None,
        phase: WebsitePhase | None,
    ) -> None:
        discover_one_state(
            step.state_code,
            db_url,
            output=args.output,
            multi=multi,
            skip_homepage_scrape=args.skip_homepage_scrape,
            data_center_jids=data_center_jids,
            load=bool(args.load),
            python=sys.executable,
            max_videos=int(args.max_videos),
            min_duration_seconds=int(args.min_duration_seconds),
            recheck_after_days=int(args.recheck_after_days),
            entities=step.entities,
            days=int(args.days),
            launch=step.launch,
            launch_min_population=int(args.launch_min_population),
            issues=issues,
            site_pool_size=args.site_pool,
            load_batch_size=int(args.load_batch_size),
            load_batch_seconds=float(args.load_batch_seconds),
            timer=timer,
            offload_leased_hosts=offload_leased_hosts or None,
            skip_jids=skip_jids,
            band=step.band,
            sites_only=step.sites_only,
            page_prover=page_prover,
            **({"rows": rows} if rows is not None else {}),
            **({"site_reads": site_reads} if site_reads is not None else {}),
            **({"phase": phase} if phase is not None else {}),
            platform_links_out=band_platform_links if step.sites_only else None,
            key_pool=key_pool,
        )

    try:
        start_pacific_date = datetime.now(_QUOTA_TZ).date()
        use_tail = bool(args.tail_sites_only) and int(args.min_population) > 0 and not cohort
        if args.order == "largest-first":
            passes = largest_first_passes(
                states,
                entities,
                min_population=int(args.min_population),
                tail_sites_only=use_tail,
            )
        else:
            passes = [
                DiscoverPass(state, ents, launch=launch)
                for launch, state, ents in plan_passes(
                    states, entities, order=args.order, launch_only=bool(args.launch_only)
                )
            ]
        band_platform_links: list[dict[str, Any]] = []
        # Consecutive website passes (one size band or district type, every state) share one open website pool (#5176, #5455).
        for group_key, group in itertools.groupby(
            passes, key=lambda st: (st.band, st.entities, st.tail) if st.sites_only else False
        ):
            steps = list(group)
            group_is_sites_only = all(st.sites_only for st in steps)
            group_is_tail = any(st.tail for st in steps)
            if group_is_tail and tail_cutoff_reached(start_pacific_date):
                logger.info(
                    "Stopping free website tail pass before midnight Pacific quota reset so the next round starts with fresh quota (#5455)"
                )
                break
            share = bool(group_key) and not args.skip_homepage_scrape and args.site_pool != 0
            rows_of: dict[int, list[dict[str, Any]]] = {}
            site_reads: SharedSiteReads[Any] | None = None
            phase: WebsitePhase | None = None
            stopped = False
            try:
                if share:
                    wait_until_vpn_up("read websites")
                    rows_of = {n: rows_for(step) for n, step in enumerate(steps)}
                    site_reads = open_site_reads(
                        [row for n in range(len(steps)) for row in rows_of[n]],
                        site_pool=args.site_pool,
                        recheck_after_days=int(args.recheck_after_days),
                    )
                if site_reads is None:
                    batches = ((n, rows_of.get(n)) for n in range(len(steps)))
                else:
                    phase = WebsitePhase()
                    batches = as_websites_arrive(rows_of, site_reads, int(args.recheck_after_days))
                for n, rows in batches:
                    if group_is_tail and tail_cutoff_reached(start_pacific_date):
                        logger.info(
                            "Stopping free website tail pass before midnight Pacific quota reset so the next round starts with fresh quota (#5455)"
                        )
                        stopped = True
                        if phase is not None:
                            phase.stopping = True
                        break
                    wait_until_vpn_up(f"discover {steps[n].state_code}")
                    run_step(steps[n], rows, site_reads, phase)
                    if phase is not None:
                        phase.flush_due()
            except KeyboardInterrupt:
                stopped = True
                if phase is not None:
                    phase.stopping = True
                raise
            finally:
                try:
                    if phase is not None:
                        phase.finish()
                finally:
                    if site_reads is not None:
                        site_reads.close()
            if stopped and group_is_tail:
                break
            if group_is_sites_only and not stopped and band_platform_links:
                if group_is_tail and tail_cutoff_reached(start_pacific_date):
                    band_platform_links.clear()
                    break
                run_platform_links_before_search(band_platform_links, dsn=db_url, apply=bool(args.load))
                band_platform_links.clear()
    finally:
        logger.info("Discover tried {} places this run; latest window: {}", timer.places, timer.summary())
        write_discover_action_required(issues, out_dir=action_dir, stamp=action_stamp)
    return 0


def run_plan(states: list[str], *, order: str = "checked", launch_only: bool = False) -> list[tuple[str | None, str]]:
    """``[(launch_filter, state), ...]`` in run order (#3563).

    ``checked``: each state once, everything in it. ``launch-first``: the launch set in every state, then the rest
    in every state. ``launch_only``: the launch set in every state and nothing else.
    """
    if order not in ORDER_CHOICES:
        raise ValueError(f"Unknown order {order!r}; expected one of {', '.join(ORDER_CHOICES)}")
    if launch_only:
        return [("only", s) for s in states]
    if order == "launch-first":
        return [("only", s) for s in states] + [("exclude", s) for s in states]
    return [(None, s) for s in states]


def plan_passes(
    states: list[str], entities: Iterable[str], *, order: str = "checked", launch_only: bool = False
) -> list[tuple[str | None, str, tuple[str, ...]]]:
    """``[(launch_filter, state, entities), ...]`` in run order (#3563, #4557).

    Counties, cities and towns follow :func:`run_plan`. Then each late pass runs over every state in turn: school
    districts (#4937), then special districts (#4557). So no school district is searched before every state's cities
    and towns, and no special district before every school district. The launch set holds neither, so ``launch_only``
    leaves them out.
    """
    wanted = tuple(entities)
    first = tuple(e for e in wanted if e not in LATE_ENTITIES)
    passes: list[tuple[str | None, str, tuple[str, ...]]] = []
    if first:
        passes += [(launch, st, first) for launch, st in run_plan(states, order=order, launch_only=launch_only)]
    if not launch_only:
        for late_pass in LATE_PASSES:
            late = tuple(e for e in wanted if e in late_pass)
            if late:
                passes += [(None, st, late) for st in states]
    return passes


_QUOTA_TZ = ZoneInfo("America/Los_Angeles")
# Stop free website tail passes 10 minutes before midnight Pacific so discover-watch starts fresh at 2:05 AM CT (#5455).
TAIL_QUOTA_RESET_BUFFER_MINUTES = 10


def tail_cutoff_reached(
    start_pacific_date: date,
    *,
    now: datetime | None = None,
    buffer_minutes: int = TAIL_QUOTA_RESET_BUFFER_MINUTES,
) -> bool:
    """True once Pacific time is within ``buffer_minutes`` of the next midnight quota reset (#5455)."""
    current = (now or datetime.now(UTC)).astimezone(_QUOTA_TZ)
    if current.date() > start_pacific_date:
        return True
    cutoff_minutes = max(0, 24 * 60 - max(0, int(buffer_minutes)))
    return (current.hour * 60 + current.minute) >= cutoff_minutes


@dataclass(frozen=True)
class DiscoverPass:
    """One call of :func:`discover_one_state`."""

    state_code: str
    entities: tuple[str, ...]
    launch: str | None = None
    band: tuple[int, int | None] | None = None
    sites_only: bool = False
    tail: bool = False


def population_bands(min_population: int = 0) -> list[tuple[int, int | None]]:
    """``[(from, up to), ...]``, biggest first, stopping at ``min_population`` (#5149)."""
    floor = max(0, int(min_population))
    bands: list[tuple[int, int | None]] = []
    ceiling: int | None = None
    for start in POPULATION_BANDS:
        if ceiling is not None and ceiling <= floor:
            break
        bands.append((max(start, floor), ceiling))
        ceiling = start
    return bands


def largest_first_passes(
    states: list[str],
    entities: Iterable[str],
    *,
    min_population: int = 0,
    tail_sites_only: bool = False,
) -> list[DiscoverPass]:
    """The biggest places in every state first, and websites before searches (#5149, #5455).

    Each population band runs over every state twice: once reading websites, which is free, then once spending
    YouTube searches on the places still without a channel. School and special districts have no population: with no
    floor they keep their late passes (#4937, #4557). With a floor and ``tail_sites_only=True``, after all floored
    search bands finish, Discover appends free ``sites_only`` tail passes over places under the floor, school
    districts, and special districts (zero YouTube API search quota spent).
    """
    wanted = tuple(entities)
    first = tuple(e for e in wanted if e not in LATE_ENTITIES)
    passes: list[DiscoverPass] = []
    if first:
        passes += [
            DiscoverPass(st, first, band=band, sites_only=phase == "sites")
            for band in population_bands(min_population)
            for phase in PHASES
            for st in states
        ]
    if min_population <= 0:
        for late_pass in LATE_PASSES:
            late = tuple(e for e in wanted if e in late_pass)
            if late:
                passes += [DiscoverPass(st, late) for st in states]
    elif tail_sites_only:
        if first:
            passes += [
                DiscoverPass(st, first, band=(0, int(min_population)), sites_only=True, tail=True)
                for st in states
            ]
        for late_pass in LATE_PASSES:
            late = tuple(e for e in wanted if e in late_pass)
            if late:
                passes += [DiscoverPass(st, late, sites_only=True, tail=True) for st in states]
    return passes


if __name__ == "__main__":
    raise SystemExit(main())
