"""Resolve the YouTube links the website survey found on government sites, with cheap API calls (#3563).

The survey (``scrapers.discovery.survey_meeting_sources``) saves every YouTube link it finds on a government's own
site in ``bronze.bronze_jurisdiction_meeting_source`` (``platform = 'youtube'``). Thousands of those places still
have no channel in ``intermediate.int_events_channels`` and no video in ``bronze.bronze_event_youtube``, while
Discover spends 100 quota units per ``search.list`` looking for them by name.

This tool reads those links and resolves them with the cheap list calls instead:

- ``/channel/UC…`` and ``live_stream?channel=UC…`` links: the id is in the link.
- videos (``watch?v=``, ``youtu.be/``, ``/embed/``, ``/shorts/``, ``/live/``): ``videos.list``, 50 ids per call.
- playlists (``list=``): ``playlists.list``, 50 ids per call.
- ``/@handle``, ``/c/name``: ``channels.list?forHandle`` (1 unit each); ``/user/name``: ``forUsername``.
- every channel found: ``channels.list`` (title, description, statistics), 50 ids per call.

A channel is kept only when it passes the same checks Discover uses:

- the link was found on the government's own site (its website host, or a ``.gov``, ``.mil`` or state or local ``.us`` page);
- the junk-channel gate (``bronze.bronze_events_channels.flagged_as_junk``, or ``is_government = false``);
- the name check: a title that names another government is rejected (``title_names_other_government``), and a
  channel reached only through an embedded video or playlist must name this government (``names_government``),
  because a town's page can embed anyone's video.

The output is Discover's candidates CSV (``discovery_method = survey_link``); ``--load`` catalogs it per state with
``load_channel_candidates_to_catalog.py`` (20 most recent videos from the last 45 days by default).

Examples::

    # Count the links and the quota it would take, no API calls
    python -m scrapers.youtube.resolve_survey_youtube_links --dry-run

    # Launch set first, all states, then catalog what passed
    python -m scrapers.youtube.resolve_survey_youtube_links --order launch-first --load
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
from loguru import logger

from scrapers.discovery.channel_government_mismatch import title_names_other_government
from scrapers.discovery.survey_meeting_sources import Government, names_government
from scrapers.youtube.load_missing_county_channels import (
    DEFAULT_DAYS,
    DEFAULT_LAUNCH_MIN_POPULATION,
    DEFAULT_MAX_VIDEOS,
    launch_set_sql,
    load_candidates_for_state,
    resolve_database_url,
)
from scrapers.youtube.youtube_api_keys import (
    YouTubeKeyPool,
    api_error_summary,
    is_quota_error,
)

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
USER_AGENT = "open-navigator/1.0"  # short: names us, no web address (#3561)
ENTITY_TYPES: tuple[str, ...] = ("county", "municipality", "township", "school_district")
DEFAULT_ENTITY_TYPES: tuple[str, ...] = ("county", "municipality")
ORDER_CHOICES: tuple[str, ...] = ("checked", "launch-first")
DEFAULT_OUTPUT = "data/cache/youtube_survey_link_candidates.csv"
DISCOVERY_METHOD = "survey_link"
SOURCE_PRIORITY = "scraped_official_website"
STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin",
    "WY": "Wyoming", "PR": "Puerto Rico",
}

_CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_PLAYLIST_ID = re.compile(r"^(PL|UU|FL|OL|LL)[A-Za-z0-9_-]{10,}$")
_HANDLE = re.compile(r"^[A-Za-z0-9._-]{3,100}$")
_YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")


# -- links -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class LinkRef:
    """What a YouTube link points at: ``channel``, ``handle``, ``custom``, ``user``, ``video`` or ``playlist``."""

    kind: str
    value: str


def _is_youtube_host(host: str) -> bool:
    host = host.lower().split(":")[0]
    return any(host == h or host.endswith("." + h) for h in _YOUTUBE_HOSTS)


def parse_youtube_link(url: str) -> LinkRef | None:
    """Classify one YouTube URL; ``None`` when it points at nothing a list call can resolve."""
    raw = (url or "").strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = "https://" + raw
    parsed = urlparse(raw)
    host = (parsed.netloc or "").lower()
    if not _is_youtube_host(host):
        return None
    parts = [p for p in parsed.path.split("/") if p]
    query = parse_qs(parsed.query)

    channel_q = (query.get("channel") or [""])[0]
    if channel_q and _CHANNEL_ID.match(channel_q):
        return LinkRef("channel", channel_q)
    if host.endswith("youtu.be"):
        if parts and _VIDEO_ID.match(parts[0]):
            return LinkRef("video", parts[0])
        return None
    if parts and parts[0] == "channel" and len(parts) > 1 and _CHANNEL_ID.match(parts[1]):
        return LinkRef("channel", parts[1])
    if parts and parts[0].startswith("@") and _HANDLE.match(parts[0][1:]):
        return LinkRef("handle", parts[0][1:])
    if parts and parts[0] in ("c", "user") and len(parts) > 1 and _HANDLE.match(parts[1]):
        return LinkRef("custom" if parts[0] == "c" else "user", parts[1])
    video = (query.get("v") or [""])[0]
    if parts and parts[0] in ("embed", "shorts", "live", "v") and len(parts) > 1 and _VIDEO_ID.match(parts[1]):
        video = parts[1]
    if video and _VIDEO_ID.match(video):
        return LinkRef("video", video)
    playlist = (query.get("list") or [""])[0]
    if playlist and _PLAYLIST_ID.match(playlist):
        return LinkRef("playlist", playlist)
    return None


def _host(url: str) -> str:
    raw = (url or "").strip()
    if raw and "://" not in raw:
        raw = "https://" + raw
    host = (urlparse(raw).netloc or "").lower().split(":")[0]
    return host.removeprefix("www.")


def _is_local_us_government_host(host: str) -> bool:
    """A state or local ``.us`` host (``state.nj.us``, ``townoffoo.ny.us``, ``isd.k12.tx.us``), not any ``.us`` site."""
    labels = host.split(".")
    return len(labels) >= 3 and labels[-1] == "us" and (labels[-2].upper() in STATE_NAMES or labels[-2] == "k12")


def found_on_government_site(found_on: str, website_url: str) -> bool:
    """The page the link was on belongs to this government (its website's host) or to a government domain."""
    page = _host(found_on)
    if not page:
        return False
    if page.endswith((".gov", ".mil")) or _is_local_us_government_host(page):
        return True
    site = _host(website_url)
    if not site:
        return False
    return page == site or page.endswith("." + site) or site.endswith("." + page)


# -- API -------------------------------------------------------------------------------------------------------
class YouTubeListClient:
    """Sync YouTube Data API list calls with the key pool: rotate on quotaExceeded, log every skip (#3563)."""

    def __init__(
        self,
        pool: YouTubeKeyPool,
        http: httpx.Client | None = None,
        *,
        delay_seconds: float = 0.2,
    ) -> None:
        self.pool = pool
        self.http = http or httpx.Client(timeout=30.0, headers={"User-Agent": USER_AGENT})
        self.delay_seconds = delay_seconds
        self.calls = 0
        self.units = 0
        self.skipped = 0

    def get(self, endpoint: str, params: dict[str, Any], what: str) -> dict[str, Any] | None:
        while True:
            key = self.pool.current()
            if not key:
                self.skipped += 1
                self.pool.note_skipped(what)
                return None
            if self.calls and self.delay_seconds:
                time.sleep(self.delay_seconds)
            self.calls += 1
            try:
                response = self.http.get(f"{YOUTUBE_API_BASE}/{endpoint}", params={**params, "key": key})
            except httpx.HTTPError as exc:
                # The exception text can quote the request URL, which carries the key.
                logger.error("YouTube API {} failed for {}: {}", endpoint, what, type(exc).__name__)
                return None
            try:
                data = response.json()
            except ValueError:
                data = None
            if is_quota_error(data):
                self.pool.mark_exhausted(key, f"{endpoint} for {what}")
                continue
            self.units += 1  # every list call used here costs 1 unit
            if not isinstance(data, dict):
                logger.error("YouTube API {} for {} answered HTTP {} with no JSON", endpoint, what, response.status_code)
                return None
            if data.get("error"):
                logger.error(
                    "YouTube API {} failed on {} for {}: {}",
                    endpoint, self.pool.label(key), what, api_error_summary(data),
                )
                return None
            return data

    def list_batched(self, endpoint: str, ids: Sequence[str], part: str, what: str) -> dict[str, dict[str, Any]]:
        """``<endpoint>.list`` for up to 50 ids per call, keyed by id."""
        out: dict[str, dict[str, Any]] = {}
        unique = [i for i in dict.fromkeys(ids) if i]
        for start in range(0, len(unique), 50):
            chunk = unique[start:start + 50]
            data = self.get(endpoint, {"part": part, "id": ",".join(chunk), "maxResults": 50}, f"{what} ({len(chunk)} ids)")
            for item in (data or {}).get("items") or []:
                if item.get("id"):
                    out[str(item["id"])] = item
        return out

    def channel_for(self, kind: str, name: str) -> str | None:
        """``channels.list?forHandle`` / ``forUsername``: the channel id, or ``None``."""
        param = "forUsername" if kind == "user" else "forHandle"
        value = name if kind == "user" else f"@{name.lstrip('@')}"
        data = self.get("channels", {"part": "id", param: value}, f"{param} {value}")
        items = (data or {}).get("items") or []
        return str(items[0]["id"]) if items and items[0].get("id") else None


# -- rows -------------------------------------------------------------------------------------------------------
@dataclass
class SurveyLink:
    jurisdiction_id: str
    state_code: str
    jurisdiction_type: str
    name: str
    url: str
    found_on: str = ""
    website_url: str = ""
    is_launch: bool = False


@dataclass
class ChannelEvidence:
    channel_id: str
    direct: int = 0  # links straight to the channel (id, handle, user, custom)
    via_media: int = 0  # links to one of its videos or playlists
    urls: list[str] = field(default_factory=list)


def survey_links_sql(*, with_states: bool, launch_only: bool, launch_first: bool) -> str:
    """Survey YouTube links for jurisdictions with no channel and no video in our YouTube tables (#3563)."""
    # Filter the links first, then join the websites once (a per-row LATERAL over the unindexed
    # int_jurisdiction_websites took minutes for 18,000 links).
    state_filter = "          AND s.state_code = ANY(%(states)s)\n" if with_states else ""
    sql = f"""
        WITH m AS (
            SELECT s.jurisdiction_id, s.state_code, s.jurisdiction_type, s.url, COALESCE(s.found_on, '') AS found_on
            FROM bronze.bronze_jurisdiction_meeting_source s
            WHERE s.platform = 'youtube'
              AND s.jurisdiction_type = ANY(%(types)s)
{state_filter}              AND NOT EXISTS (SELECT 1 FROM intermediate.int_events_channels c
                              WHERE c.jurisdiction_id = s.jurisdiction_id)
              AND NOT EXISTS (SELECT 1 FROM bronze.bronze_event_youtube e WHERE e.jurisdiction_id = s.jurisdiction_id)
        ),
        w AS (
            SELECT DISTINCT ON (iw.jurisdiction_id) iw.jurisdiction_id, iw.website_url
            FROM intermediate.int_jurisdiction_websites iw
            WHERE iw.jurisdiction_id IN (SELECT jurisdiction_id FROM m) AND COALESCE(iw.website_url, '') <> ''
            ORDER BY iw.jurisdiction_id, iw.website_source NULLS LAST, iw.website_url
        )
        SELECT m.jurisdiction_id, m.state_code, m.jurisdiction_type, j.name, m.url, m.found_on,
               COALESCE(NULLIF(p.website_url, ''), w.website_url, '') AS website_url,
               COALESCE(({launch_set_sql('p')}), false) AS is_launch
        FROM m
        JOIN intermediate.int_jurisdictions j ON j.jurisdiction_id = m.jurisdiction_id
        LEFT JOIN public.jurisdictions p ON p.jurisdiction_id = m.jurisdiction_id
        LEFT JOIN w ON w.jurisdiction_id = m.jurisdiction_id
        WHERE true
    """
    if launch_only:
        sql += f"          AND ({launch_set_sql('p')})\n"
    order = "is_launch DESC, " if launch_first else ""
    sql += f"        ORDER BY {order}m.state_code, j.name, m.jurisdiction_id, m.url"
    return sql


def fetch_survey_links(
    database_url: str,
    *,
    entity_types: Sequence[str],
    states: Sequence[str] = (),
    launch_only: bool = False,
    launch_first: bool = False,
    launch_min_population: int = DEFAULT_LAUNCH_MIN_POPULATION,
) -> list[SurveyLink]:
    import psycopg2

    sql = survey_links_sql(with_states=bool(states), launch_only=launch_only, launch_first=launch_first)
    params: dict[str, Any] = {
        "types": list(entity_types),
        "states": [s.upper() for s in states],
        "launch_pop": int(launch_min_population),
    }
    with psycopg2.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return [
        SurveyLink(
            jurisdiction_id=r[0], state_code=(r[1] or "").upper(), jurisdiction_type=r[2] or "", name=r[3] or "",
            url=r[4] or "", found_on=r[5] or "", website_url=r[6] or "", is_launch=bool(r[7]),
        )
        for r in rows
    ]


def fetch_channel_flags(database_url: str, channel_ids: Sequence[str]) -> dict[str, str]:
    """Channels the junk gate refuses: ``{channel_id: reason}`` (same rule as ``YouTubeEventsLoader.is_channel_flagged``)."""
    if not channel_ids:
        return {}
    import psycopg2

    with psycopg2.connect(database_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
                SELECT channel_id, flagged_as_junk, flag_reason, is_government
                FROM bronze.bronze_events_channels
                WHERE channel_id = ANY(%s)
                """,
            (list(channel_ids),),
        )
        rows = cur.fetchall()
    out: dict[str, str] = {}
    for cid, flagged, reason, is_gov in rows:
        if flagged:
            out[cid] = reason or "Flagged as junk"
        elif is_gov is False:
            out[cid] = "Confirmed non-government channel"
    return out


# -- resolve + gate ---------------------------------------------------------------------------------------------
def plan_lookups(links: Iterable[SurveyLink]) -> dict[str, set[str]]:
    """Ids per kind across all links (one batched lookup per kind)."""
    plan: dict[str, set[str]] = defaultdict(set)
    for link in links:
        ref = parse_youtube_link(link.url)
        if ref:
            plan[ref.kind].add(ref.value)
    return plan


def estimate_units(plan: dict[str, set[str]]) -> int:
    """Quota units a resolve would spend (upper bound: every channel found is new)."""
    def batches(n: int) -> int:
        return (n + 49) // 50

    channel_upper = len(plan.get("channel", ())) + len(plan.get("handle", ())) + len(plan.get("custom", ())) \
        + len(plan.get("user", ())) + len(plan.get("video", ())) + len(plan.get("playlist", ()))
    return (
        batches(len(plan.get("video", ())))
        + batches(len(plan.get("playlist", ())))
        + len(plan.get("handle", ())) + len(plan.get("custom", ())) + len(plan.get("user", ()))
        + batches(channel_upper)
    )


def resolve_channel_ids(plan: dict[str, set[str]], api: YouTubeListClient) -> dict[tuple[str, str], str]:
    """``{(kind, value): channel_id}`` for every link the API could place."""
    out: dict[tuple[str, str], str] = {}
    for cid in plan.get("channel", ()):
        out[("channel", cid)] = cid
    for vid, item in api.list_batched("videos", sorted(plan.get("video", ())), "snippet", "videos.list").items():
        cid = (item.get("snippet") or {}).get("channelId")
        if cid:
            out[("video", vid)] = cid
    for pid, item in api.list_batched("playlists", sorted(plan.get("playlist", ())), "snippet", "playlists.list").items():
        cid = (item.get("snippet") or {}).get("channelId")
        if cid:
            out[("playlist", pid)] = cid
    for kind in ("handle", "custom", "user"):
        for name in sorted(plan.get(kind, ())):
            cid = api.channel_for(kind, name)
            if cid:
                out[(kind, name)] = cid
    return out


def _government(link: SurveyLink) -> Government:
    return Government(
        jurisdiction_id=link.jurisdiction_id,
        geoid=None,
        name=link.name,
        state_code=link.state_code,
        state=STATE_NAMES.get(link.state_code, link.state_code),
        jurisdiction_type=link.jurisdiction_type,
    )


def choose_candidates(
    links: Sequence[SurveyLink],
    resolved: dict[tuple[str, str], str],
    channels: dict[str, dict[str, Any]],
    flags: dict[str, str],
) -> tuple[list[dict[str, Any]], Counter]:
    """One candidate row per jurisdiction that has a channel passing every check, plus reject counts by reason."""
    rejects: Counter = Counter()
    by_jid: dict[str, list[SurveyLink]] = defaultdict(list)
    for link in links:
        by_jid[link.jurisdiction_id].append(link)

    rows: list[dict[str, Any]] = []
    for jid, jlinks in by_jid.items():
        first = jlinks[0]
        evidence: dict[str, ChannelEvidence] = {}
        for link in jlinks:
            ref = parse_youtube_link(link.url)
            if ref is None:
                rejects["unparsed_link"] += 1
                continue
            if not found_on_government_site(link.found_on, link.website_url):
                rejects["found_off_government_site"] += 1
                continue
            cid = resolved.get((ref.kind, ref.value))
            if not cid:
                rejects["not_resolved"] += 1
                continue
            ev = evidence.setdefault(cid, ChannelEvidence(cid))
            if ref.kind in ("video", "playlist"):
                ev.via_media += 1
            else:
                ev.direct += 1
            ev.urls.append(link.url)

        gov = _government(first)
        jtype_for_guard = "county" if first.jurisdiction_type == "county" else "municipality"
        passed: list[tuple[ChannelEvidence, dict[str, Any]]] = []
        for cid, ev in evidence.items():
            item = channels.get(cid)
            if not item:
                rejects["channel_not_found"] += 1
                continue
            if cid in flags:
                rejects["junk_gate"] += 1
                logger.info("✗ {} ({}): junk gate refuses {} ({})", first.name, jid, cid, flags[cid])
                continue
            snippet = item.get("snippet") or {}
            title = str(snippet.get("title") or "")
            handle = str(snippet.get("customUrl") or "")
            channel_url = f"https://www.youtube.com/{handle}" if handle.startswith("@") else ""
            other = title_names_other_government(
                title,
                jurisdiction_name=first.name,
                jurisdiction_type=jtype_for_guard,
                state_code=first.state_code,
                channel_url=channel_url,
            )
            if other:
                rejects["names_other_government"] += 1
                logger.info("✗ {} ({}): {} names another government ({})", first.name, jid, title, other)
                continue
            if not ev.direct and not names_government(title, gov):
                rejects["video_channel_not_named"] += 1
                logger.debug("✗ {} ({}): embedded video's channel {!r} does not name it", first.name, jid, title)
                continue
            passed.append((ev, item))

        if not passed:
            rejects["jurisdiction_no_channel"] += 1
            continue
        passed.sort(
            key=lambda p: (p[0].direct, p[0].via_media, int((p[1].get("statistics") or {}).get("videoCount") or 0)),
            reverse=True,
        )
        ev, item = passed[0]
        snippet = item.get("snippet") or {}
        stats = item.get("statistics") or {}
        rows.append(
            {
                "jurisdiction_id": jid,
                "county_name": first.name,
                "jurisdiction_type": first.jurisdiction_type,
                "state_code": first.state_code,
                "website_url": first.website_url,
                "channel_id": ev.channel_id,
                "channel_url": f"https://www.youtube.com/channel/{ev.channel_id}",
                "channel_title": str(snippet.get("title") or ""),
                "video_count": stats.get("videoCount", ""),
                "subscriber_count": stats.get("subscriberCount", ""),
                "view_count": stats.get("viewCount", ""),
                "latest_upload": "",
                "policy_score": "",
                "discovery_method": DISCOVERY_METHOD,
                "candidate_count": len(passed),
                "top_candidates": " || ".join(str((p[1].get("snippet") or {}).get("title") or "") for p in passed[:3]),
                "source_priority": SOURCE_PRIORITY,
                "scraped_discovered_at": "",
                "confidence": 0.9 if ev.direct else 0.8,
                "is_launch": first.is_launch,
            }
        )
    return rows, rejects


def resolve(
    links: Sequence[SurveyLink],
    api: YouTubeListClient,
    flag_lookup,
) -> tuple[list[dict[str, Any]], Counter]:
    """Resolve every link, look up every channel once, then gate per jurisdiction."""
    plan = plan_lookups(links)
    resolved = resolve_channel_ids(plan, api)
    channel_ids = sorted(set(resolved.values()))
    channels = api.list_batched("channels", channel_ids, "snippet,statistics", "channels.list")
    flags = flag_lookup(channel_ids) if channel_ids else {}
    return choose_candidates(links, resolved, channels, flags)


def write_state_csvs(rows: Sequence[dict[str, Any]], output: Path) -> dict[str, Path]:
    """One Discover-format CSV per state (``<stem>_<ST>.csv``), as the catalog loader takes one state at a time."""
    by_state: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_state[row["state_code"]].append(row)
    paths: dict[str, Path] = {}
    for state, state_rows in sorted(by_state.items()):
        path = output.with_name(f"{output.stem}_{state}{output.suffix}")
        _write_all_csv(state_rows, path)
        paths[state] = path
    return paths


def _write_all_csv(rows: Sequence[dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys()) if rows else ["jurisdiction_id"]
    with output.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def parse_entity_types(raw: str) -> tuple[str, ...]:
    out: list[str] = []
    for part in (raw or "").split(","):
        key = part.strip().lower()
        if not key:
            continue
        if key not in ENTITY_TYPES:
            raise ValueError(f"Unknown entity {part!r}; expected a subset of {', '.join(ENTITY_TYPES)}")
        if key not in out:
            out.append(key)
    if not out:
        raise ValueError(f"--entities must name at least one of {', '.join(ENTITY_TYPES)}")
    return tuple(out)


def main(argv: list[str] | None = None) -> int:
    from core_lib.redact import install_log_redaction

    install_log_redaction()  # no credential in any log line of this run (#882)
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--states", default="", help="Comma-separated state codes (default: all)")
    p.add_argument(
        "--entities",
        default=",".join(DEFAULT_ENTITY_TYPES),
        help=f"Jurisdiction types: subset of {', '.join(ENTITY_TYPES)} (default: {','.join(DEFAULT_ENTITY_TYPES)})",
    )
    p.add_argument("--order", choices=ORDER_CHOICES, default="launch-first",
                   help="launch-first (default): counties and cities of 10,000+ first; checked: by state and name")
    p.add_argument("--launch-only", action="store_true", help="Only the launch set")
    p.add_argument("--launch-min-population", type=int, default=DEFAULT_LAUNCH_MIN_POPULATION)
    p.add_argument("--limit", type=int, default=0, help="Stop after this many jurisdictions (0 = all)")
    p.add_argument("--output", default=DEFAULT_OUTPUT, help=f"Candidates CSV (default: {DEFAULT_OUTPUT})")
    p.add_argument("--dry-run", action="store_true", help="Count links and the quota it would take; no API calls")
    p.add_argument("--load", action="store_true", help="Catalog the accepted channels per state after resolving")
    p.add_argument("--max-videos", type=int, default=DEFAULT_MAX_VIDEOS)
    p.add_argument("--days", type=int, default=DEFAULT_DAYS, help="0 = no date limit")
    p.add_argument("--min-duration-seconds", type=int, default=120)
    p.add_argument("--database-url", default="", help="Postgres URL override")
    p.add_argument("--target", choices=("dev", "prod"), default="dev")
    args = p.parse_args(argv)

    try:
        entity_types = parse_entity_types(args.entities)
    except ValueError as exc:
        logger.error("{}", exc)
        return 2
    states = [s.strip().upper() for s in args.states.split(",") if s.strip()]
    try:
        db_url = resolve_database_url(args.database_url, target=args.target)
    except (RuntimeError, ValueError) as exc:
        logger.error("{}", exc)
        return 2

    links = fetch_survey_links(
        db_url,
        entity_types=entity_types,
        states=states,
        launch_only=bool(args.launch_only),
        launch_first=args.order == "launch-first",
        launch_min_population=int(args.launch_min_population),
    )
    if args.limit and args.limit > 0:
        keep: list[str] = []
        for link in links:
            if link.jurisdiction_id not in keep:
                keep.append(link.jurisdiction_id)
        allowed = set(keep[: args.limit])
        links = [link for link in links if link.jurisdiction_id in allowed]
    jurisdictions = len({link.jurisdiction_id for link in links})
    plan = plan_lookups(links)
    logger.info(
        "Survey YouTube links with no channel yet: {:,} links, {:,} jurisdictions ({:,} in the launch set); {}",
        len(links),
        jurisdictions,
        len({link.jurisdiction_id for link in links if link.is_launch}),
        ", ".join(f"{k} {len(v):,}" for k, v in sorted(plan.items())) or "nothing to resolve",
    )
    pool = YouTubeKeyPool.from_env()
    logger.info(
        "About {:,} quota units (search.list would take {:,}); {} of {} key(s) in quota today",
        estimate_units(plan), jurisdictions * 100, pool.available_count(), pool.size,
    )
    if args.dry_run or not links:
        return 0
    if not pool.has_keys:
        logger.error("No YOUTUBE_API_KEY configured")
        return 2

    api = YouTubeListClient(pool)
    rows, rejects = resolve(links, api, lambda ids: fetch_channel_flags(db_url, ids))
    output = Path(args.output).expanduser()
    _write_all_csv(rows, output)
    logger.success(
        "{:,} of {:,} jurisdictions have a checked channel ({:,} API calls, {:,} units, {:,} skipped); wrote {}",
        len(rows), jurisdictions, api.calls, api.units, api.skipped, output,
    )
    if rejects:
        logger.info("Not kept: {}", ", ".join(f"{k} {v:,}" for k, v in rejects.most_common()))
    if api.skipped:
        logger.error(
            "{:,} API call(s) were SKIPPED because every key is out of quota; re-run after midnight Pacific",
            api.skipped,
        )

    if args.load and rows:
        from scrapers.youtube.vpn_guard import wait_until_vpn_up

        failed = 0
        for state, path in write_state_csvs(rows, output).items():
            wait_until_vpn_up(f"survey-link load {state}")
            ec = load_candidates_for_state(
                path,
                state,
                python=sys.executable,
                max_videos=int(args.max_videos),
                min_duration_seconds=int(args.min_duration_seconds),
                days=int(args.days),
            )
            if ec != 0:
                failed += 1
                logger.warning("Catalog load for {} exited {}", state, ec)
        return 1 if failed else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
