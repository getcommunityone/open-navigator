"""Find agendas, minutes, meeting calendars, iCal feeds, and known meeting platforms
on government websites that have no meeting page on record (#4446).

Reads candidates from ``public.jurisdictions`` where ``website_url`` is populated and no
row exists in ``public.jurisdiction_meeting_source``, ordered biggest population first
(nulls last). Follows same-host links from ``website_url`` whose anchor text or URL
mentions ``agenda``, ``minutes``, ``meeting``, ``calendar``, ``council``, ``commission``,
``board``, ``hearing``, or ``ical``/``.ics`` (at most ``--max-pages 25`` pages per site).

Politeness rules (AGENTS.md, "Scraping"):

* Identifies as the shared ``open-navigator`` ``User-Agent`` from ``core_lib.http``.
* One request in flight per host, at least ``--min-interval 2.0`` seconds apart, up to
  ``--hosts-at-once 8`` different hosts concurrently.
* Reads ``robots.txt`` once per origin. Honours larger ``Crawl-delay`` values on every
  host. ``Disallow`` rules are respected on non-government hosts and do not block
  government public-record hosts (``.gov``, ``.mil``, state/local ``.us``).
* Never logs in and never bypasses CAPTCHAs or bot checks. Stops immediately for a host
  on HTTP ``403``, HTTP ``429``, a bot-check interstitial, or a login wall.

Usage::

    python -m scrapers.meeting_pages.find --limit 100
    python -m scrapers.meeting_pages.find --states AL TN --hosts-at-once 8
    python -m scrapers.meeting_pages.find --limit 100 --apply
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from collections import Counter, defaultdict, deque
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from core_lib.http import USER_AGENT
from loguru import logger

from scrapers.discovery.browser_block import blocked_reason
from scrapers.discovery.meeting_source_fingerprints import (
    challenge_reason,
    classify_url,
    detect_meeting_sources,
)
from scrapers.discovery.page_links import _MINUTES_AS_TIME, agenda_file
from scrapers.discovery.platform_detector import detect_platform
from scrapers.state_directories.crawl import (
    HostThrottle,
    is_bot_check,
    is_government_host,
)

TABLE = "bronze.bronze_meeting_page_found"
ROBOTS_TOKEN = "open-navigator"
DEFAULT_HOSTS_AT_ONCE = 8
DEFAULT_MAX_PAGES = 25
DEFAULT_MIN_INTERVAL_S = 2.0
DEFAULT_TIMEOUT_S = 20.0
MAX_CRAWL_DELAY_S = 60.0
MAX_RESPONSE_BYTES = 3_000_000
BLOCK_STATUSES = frozenset({403, 429})

VALID_KINDS = ("platform", "agenda_list", "minutes_list", "calendar", "ical")
_KIND_PRIORITY = {kind: idx for idx, kind in enumerate(VALID_KINDS)}

# Keywords for selecting same-host links to follow and prioritizing the max_pages queue.
_FOLLOW_KEYWORD_WEIGHTS: dict[str, int] = {
    "agenda": 10,
    "minutes": 10,
    "meeting": 8,
    "calendar": 8,
    "ical": 8,
    ".ics": 8,
    "hearing": 5,
    "council": 4,
    "commission": 4,
    "board": 3,
}
_FOLLOW_KEYWORD_RE = re.compile(
    r"(?:\.ics\b|\b(?:agendas?|minutes|meetings?|calendars?|councils?|commissions?|boards?|hearings?|ical)\b)",
    re.IGNORECASE,
)

_SKIP_EXTENSIONS = (
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".tar", ".gz",
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico", ".mp3", ".mp4", ".wav",
    ".mov", ".avi", ".csv", ".txt", ".rtf", ".odt", ".xml", ".json", ".css", ".js",
)
_SOCIAL_HOSTS = (
    "facebook.com", "fb.com", "twitter.com", "x.com", "instagram.com", "linkedin.com",
    "nextdoor.com", "tiktok.com", "pinterest.com",
)
_EXTRA_VENDOR_DOMAINS: tuple[tuple[str, str], ...] = (
    ("powerdms.com", "powerdms"),
    ("townhallstreams.com", "townhallstreams"),
)
# Loose path patterns in platform_detector.PLATFORM_PATTERNS that cause false positives on
# ordinary same-host municipal pages (meeting_source_fingerprints handles /AgendaCenter and
# /CablecastPublicSite strictly).
_LOOSE_SAME_HOST_PLATFORMS = frozenset({
    "/portal/",
    "/public/0/",
    "/play/",
    "/videos/",
    "/civicsend/",
    "/documentcenter/",
})
_AGENDA_RE = re.compile(r"\b(?:agendas?|packets?)\b", re.IGNORECASE)
_MINUTES_RE = re.compile(r"\bminutes\b", re.IGNORECASE)
_CALENDAR_URL_RE = re.compile(
    r"(?:^|/)(?:calendar|calendars|events?[-_]?calendar|meeting[-_]?calendar)(?:[/._?]|$)|calendar\.aspx",
    re.IGNORECASE,
)
_CALENDAR_TEXT_RE = re.compile(r"\b(?:meeting|events?|public|council|city|county|town)?\s*calendar\b", re.IGNORECASE)
_ICAL_URL_RE = re.compile(r"(?:\.ics(?:$|[?#])|[?&](?:format|output|type)=i?ca(?:l|s)\b|[?&]ical\b)", re.IGNORECASE)
_ICAL_TEXT_RE = re.compile(r"\b(?:i-?cal(?:endar)?|\.ics)\b", re.IGNORECASE)
_LOGIN_TEXT_RE = re.compile(
    r"\b(?:sign in|log in|login required|authentication required|please log in|please sign in|enter your password)\b",
    re.IGNORECASE,
)
_DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS {TABLE} (
    jurisdiction_id text        NOT NULL,
    url             text        NOT NULL,
    kind            text        NOT NULL,
    platform        text,
    found_on        text        NOT NULL,
    found_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bronze_meeting_page_found_pkey PRIMARY KEY (jurisdiction_id, url),
    CONSTRAINT bronze_meeting_page_found_kind_chk CHECK (
        kind IN ('platform', 'agenda_list', 'minutes_list', 'calendar', 'ical')
    )
);
CREATE INDEX IF NOT EXISTS bronze_meeting_page_found_kind_idx
    ON {TABLE} (kind, platform);
"""


@dataclass(frozen=True)
class CandidateSite:
    """One government website candidate to inspect."""

    jurisdiction_id: str
    website_url: str
    name: str | None = None
    state_code: str | None = None
    population: int | None = None


@dataclass(frozen=True)
class FoundMeetingPage:
    """One discovered row for ``bronze.bronze_meeting_page_found``."""

    jurisdiction_id: str
    url: str
    kind: str
    platform: str | None
    found_on: str
    found_at: datetime


@dataclass
class HostSkip:
    """One host stopped or skipped during a run."""

    host: str
    category: str  # http_403 | http_429 | bot_check | login_wall | error
    detail: str


@dataclass
class SiteResult:
    """Outcome of crawling a single jurisdiction website."""

    jurisdiction_id: str
    website_url: str
    host: str
    status: str  # ok | http_403 | http_429 | bot_check | login_wall | error | robots_disallowed
    reason: str | None = None
    pages_fetched: int = 0
    robots_skipped: int = 0
    found: list[FoundMeetingPage] = field(default_factory=list)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def normalize_url(url: str) -> str:
    """Normalize a URL (strip fragment, convert ``webcal://`` to ``https://``)."""
    cleaned = (url or "").strip()
    if not cleaned:
        return ""
    if cleaned.lower().startswith("webcal://"):
        cleaned = "https://" + cleaned[len("webcal://"):]
    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return ""
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, ""))


def normalize_seed_url(url: str) -> str:
    """Ensure a candidate ``website_url`` has an HTTP(S) scheme."""
    cleaned = (url or "").strip()
    if not cleaned:
        return ""
    if not cleaned.lower().startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    return normalize_url(cleaned)


def host_of(url: str) -> str:
    """Normalized host (lowercase, leading ``www.`` removed)."""
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def same_host(url: str, site_url: str) -> bool:
    """True when ``url`` is on the same host as ``site_url`` (ignoring leading ``www.``)."""
    a = host_of(url)
    b = host_of(site_url)
    return bool(a and b and a == b)


def _dedup_url_key(url: str) -> str:
    parts = urlsplit(normalize_url(url))
    path = (parts.path or "/").rstrip("/") or "/"
    return f"{host_of(url)}{path}?{parts.query}"


def _host_in(host: str, suffixes: Iterable[str]) -> bool:
    return any(host == s or host.endswith("." + s) for s in suffixes)


def _slug_words(url: str) -> str:
    parts = urlsplit(url)
    return re.sub(r"[-_/.+]|%20|%2f", " ", f"{parts.path} {parts.query}".lower())


def parse_robots_crawl_delay(robots_text: str, agent: str = ROBOTS_TOKEN) -> float | None:
    """Parse ``Crawl-delay`` (including fractional seconds) for ``agent``, falling back to ``*``."""
    agent_low = agent.lower()
    current_agents: list[str] = []
    delays: dict[str, float] = {}
    in_rules = False

    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key_low = key.lower()
        if key_low == "user-agent":
            if in_rules:
                current_agents = []
                in_rules = False
            current_agents.append(value.lower())
        elif key_low == "crawl-delay":
            in_rules = True
            try:
                delay = float(value)
            except ValueError:
                continue
            if delay < 0:
                continue
            for ua in current_agents:
                if ua == agent_low or (ua and ua != "*" and ua in agent_low):
                    delays["specific"] = max(delays.get("specific", 0.0), delay)
                elif ua == "*":
                    delays["wildcard"] = max(delays.get("wildcard", 0.0), delay)
        else:
            in_rules = True

    if "specific" in delays:
        return delays["specific"]
    return delays.get("wildcard")


def is_login_wall(html: str, status_code: int = 200) -> bool:
    """True when the response appears to be a login wall rather than a public page."""
    if status_code == 401:
        return True
    if not html or len(html) > 40_000:
        return False
    low = html.lower()
    if 'type="password"' not in low and "type='password'" not in low:
        return False
    soup = BeautifulSoup(html, "html.parser")
    if len(soup.find_all("a", href=True)) > 15:
        return False
    title_text = soup.title.get_text(" ", strip=True) if soup.title else ""
    body_text = " ".join(soup.get_text(" ", strip=True).split())[:2000]
    return bool(_LOGIN_TEXT_RE.search(f"{title_text} {body_text}"))


def _detect_skip_category(status_code: int, reason: str) -> str:
    if status_code == 403 or reason in ("403", "http_403"):
        return "http_403"
    if status_code == 429 or reason in ("429", "http_429"):
        return "http_429"
    if reason == "login_wall":
        return "login_wall"
    if "challenge" in reason or "bot" in reason or "captcha" in reason:
        return "bot_check"
    return "error"


def _detect_vendor_platform(url: str, site_url: str) -> tuple[str, str] | None:
    """Return ``(platform, canonical_url)`` for a known meeting platform URL, else ``None``."""
    strict = classify_url(url)
    if strict is not None:
        platform, canonical, _media = strict
        return platform, canonical

    host = host_of(url)
    if not host or _host_in(host, _SOCIAL_HOSTS):
        return None
    for domain, platform in _EXTRA_VENDOR_DOMAINS:
        if _host_in(host, (domain,)):
            if platform == "powerdms":
                path_low = urlsplit(url).path.lower()
                if any(tok in path_low for tok in ("/login", "/signin", "/sign-in")):
                    return None
            return platform, normalize_url(url)

    detected = detect_platform(url)
    if not detected or detected == "generic":
        return None
    url_low = url.lower()
    if same_host(url, site_url):
        # Avoid false positives on loose generic paths (e.g. /videos/ or /portal/) on a town's own site.
        from scrapers.discovery.platform_detector import PLATFORM_PATTERNS

        patterns = PLATFORM_PATTERNS.get(detected, ())
        matched = [p.lower() for p in patterns if p.lower() in url_low]
        if matched and all(p in _LOOSE_SAME_HOST_PLATFORMS for p in matched):
            return None
    return detected, normalize_url(url)


def is_ical_url(url: str, text: str = "") -> bool:
    """True when a URL (and optional anchor text) represents an iCal/ICS feed."""
    if not url:
        return False
    raw_lower = url.strip().lower()
    if raw_lower.startswith("webcal://"):
        return True
    parts = urlsplit(raw_lower)
    if parts.path.endswith(".ics"):
        return True
    if _ICAL_URL_RE.search(raw_lower):
        return True
    query = parse_qs(parts.query)
    for key in ("format", "output", "type", "view"):
        if any(v in ("ical", "ics", "vcal", "icalendar") for v in query.get(key, ())):
            return True
    return bool(_ICAL_TEXT_RE.search(text) and ("cal" in parts.path or "ics" in parts.query or "ical" in parts.query))


def _follow_score(url: str, text: str) -> int:
    """Score a same-host link for following; 0 means do not follow."""
    hay = _MINUTES_AS_TIME.sub(" ", f"{text} {_slug_words(url)}")
    hits: set[str] = set()
    for match in _FOLLOW_KEYWORD_RE.finditer(hay):
        token = match.group(0).lower().rstrip("s")
        if token == "minute":
            token = "minutes"
        if token in _FOLLOW_KEYWORD_WEIGHTS:
            hits.add(token)
    if not hits:
        return 0
    return sum(_FOLLOW_KEYWORD_WEIGHTS[h] for h in hits)


def _anchor_text(node: Any) -> str:
    text = " ".join(node.get_text(" ", strip=True).split())
    if not text:
        text = " ".join(str(node.get("title") or node.get("aria-label") or "").split())
    return text[:200]


def classify_found_link(
    url: str,
    text: str,
    *,
    site_url: str,
) -> tuple[str, str | None, str] | None:
    """Classify a link directly without fetching it: ``(kind, platform, canonical_url)`` or ``None``."""
    norm = normalize_url(url)
    if not norm:
        return None
    if is_ical_url(url, text):
        return ("ical", None, norm)
    vendor = _detect_vendor_platform(norm, site_url)
    if vendor is not None:
        platform, canonical = vendor
        return ("platform", platform, canonical)
    return None


def extract_candidate_links(
    html: str,
    page_url: str,
    site_url: str,
) -> tuple[list[tuple[str, str, str | None]], list[tuple[int, str]]]:
    """Extract direct findings and ranked same-host follow links from one HTML page.

    Returns ``(direct_findings, follow_links)`` where:
    - ``direct_findings`` is a list of ``(kind, url, platform)`` (platforms and iCal feeds).
    - ``follow_links`` is a list of ``(score, url)`` sorted best-first for BFS crawling.
    """
    soup = BeautifulSoup(html, "html.parser")
    direct: dict[str, tuple[str, str, str | None]] = {}
    follow_scores: dict[str, int] = {}

    def record_direct(kind: str, url: str, platform: str | None) -> None:
        existing = direct.get(url)
        if existing is None or _KIND_PRIORITY[kind] < _KIND_PRIORITY[existing[0]]:
            direct[url] = (kind, url, platform)

    # Alternate calendar feeds (e.g. <link rel="alternate" type="text/calendar" href="...">).
    for link_node in soup.find_all("link"):
        href = link_node.get("href")
        if not isinstance(href, str) or not href.strip():
            continue
        link_type = str(link_node.get("type") or "").lower()
        joined = urljoin(page_url, href.strip())
        if "text/calendar" in link_type or is_ical_url(joined):
            norm = normalize_url(joined)
            if norm:
                record_direct("ical", norm, None)

    # Vendor links inside iframes, scripts, embeds, links, or inline JSON.
    for src in detect_meeting_sources(html, page_url):
        if src.platform and src.url:
            record_direct("platform", src.url, src.platform)

    # Anchor links: collect direct findings (platforms / iCal) and same-host follow candidates.
    for node in soup.find_all("a"):
        href = node.get("href")
        if not isinstance(href, str):
            continue
        raw_href = href.strip()
        if not raw_href or raw_href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        joined = urljoin(page_url, raw_href)
        norm = normalize_url(joined)
        if not norm:
            continue
        text = _anchor_text(node)
        hit = classify_found_link(joined, text, site_url=site_url)
        if hit is not None:
            kind, platform, canonical = hit
            record_direct(kind, canonical, platform)
            continue

        if not same_host(norm, site_url):
            continue
        path_low = urlsplit(norm).path.lower()
        if path_low.endswith(_SKIP_EXTENSIONS):
            continue
        if _dedup_url_key(norm) == _dedup_url_key(page_url):
            continue
        score = _follow_score(norm, text)
        if score > 0:
            prev = follow_scores.get(norm, 0)
            if score > prev:
                follow_scores[norm] = score

    follow = sorted(
        ((score, url) for url, score in follow_scores.items()),
        key=lambda item: (-item[0], len(item[1]), item[1]),
    )
    return list(direct.values()), follow


def classify_fetched_page(html: str, page_url: str, site_url: str) -> tuple[str, str | None] | None:
    """Classify a fetched HTML page itself as ``(kind, platform)``, or ``None``.

    Precedence matches the ``(jurisdiction_id, url)`` primary key:
    ``platform`` > ``agenda_list`` > ``minutes_list`` > ``calendar``.
    """
    norm = normalize_url(page_url)
    vendor = _detect_vendor_platform(norm, site_url)
    if vendor is not None:
        return ("platform", vendor[0])

    soup = BeautifulSoup(html, "html.parser")
    page_words = _slug_words(norm)
    page_has_agenda = bool(_AGENDA_RE.search(page_words))
    page_has_minutes = bool(_MINUTES_RE.search(page_words))
    page_names_record = page_has_agenda or page_has_minutes

    agenda_hits: set[str] = set()
    minutes_hits: set[str] = set()
    for node in soup.find_all("a"):
        href = node.get("href")
        if not isinstance(href, str) or not href.strip():
            continue
        raw_href = href.strip()
        if raw_href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        link_url = normalize_url(urljoin(norm, raw_href))
        if not link_url:
            continue
        text = _anchor_text(node)
        af = agenda_file(link_url, text, norm, site_url)
        if af is None:
            continue
        cleaned_text = _MINUTES_AS_TIME.sub(" ", text)
        cleaned_slug = _MINUTES_AS_TIME.sub(" ", _slug_words(link_url))
        is_agenda = bool(_AGENDA_RE.search(cleaned_text) or _AGENDA_RE.search(cleaned_slug))
        is_minutes = bool(_MINUTES_RE.search(cleaned_text) or _MINUTES_RE.search(cleaned_slug))
        if is_agenda:
            agenda_hits.add(link_url)
        elif is_minutes:
            minutes_hits.add(link_url)
        elif page_has_agenda:
            agenda_hits.add(link_url)
        elif page_has_minutes:
            minutes_hits.add(link_url)

    min_hits = 1 if page_names_record else 2
    total_hits = len(agenda_hits | minutes_hits)
    if total_hits >= min_hits:
        if agenda_hits:
            return ("agenda_list", None)
        if minutes_hits:
            return ("minutes_list", None)

    title_text = soup.title.get_text(" ", strip=True) if soup.title else ""
    h1_text = " ".join(h.get_text(" ", strip=True) for h in soup.find_all("h1")[:2])
    if _CALENDAR_URL_RE.search(norm) or _CALENDAR_TEXT_RE.search(f"{title_text} {h1_text}"):
        return ("calendar", None)
    return None


def _record_finding(
    findings: dict[str, FoundMeetingPage],
    *,
    jurisdiction_id: str,
    url: str,
    kind: str,
    platform: str | None,
    found_on: str,
    found_at: datetime,
) -> None:
    """Keep the highest-priority classification for each ``url`` per jurisdiction."""
    norm = normalize_url(url)
    if not norm:
        return
    existing = findings.get(norm)
    if existing is None or _KIND_PRIORITY[kind] < _KIND_PRIORITY[existing.kind]:
        findings[norm] = FoundMeetingPage(
            jurisdiction_id=jurisdiction_id,
            url=norm,
            kind=kind,
            platform=platform,
            found_on=normalize_url(found_on) or found_on,
            found_at=found_at,
        )


class PoliteHostFetcher:
    """Per-host rate-limited, robots-aware HTTP fetcher that stops hosts on blocks."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        min_interval: float = DEFAULT_MIN_INTERVAL_S,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.client = client
        self.throttle = HostThrottle(min_interval=min_interval, clock=clock)
        self._sleep = sleep
        self._timeout_s = timeout_s
        self._robots: dict[str, RobotFileParser | None] = {}
        self.blocked: dict[str, HostSkip] = {}

    def _set_host_delay(self, host: str, delay: float) -> None:
        clamped = max(self.throttle.min_interval, min(delay, MAX_CRAWL_DELAY_S))
        self.throttle._delay[host] = clamped  # noqa: SLF001

    def _stop_host(self, host: str, category: str, detail: str) -> None:
        if host not in self.blocked:
            self.blocked[host] = HostSkip(host=host, category=category, detail=detail)
            logger.info("host_stopped host={} category={} detail={}", host, category, detail)

    async def _raw_get(self, url: str) -> httpx.Response:
        host = host_of(url)
        await self.throttle.slot(host, sleep=self._sleep)
        return await self.client.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=self._timeout_s,
            follow_redirects=True,
        )

    async def _robots_for(self, url: str) -> RobotFileParser | None:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin in self._robots:
            return self._robots[origin]
        host = host_of(url)
        is_gov = is_government_host(host)
        rp: RobotFileParser | None = None
        try:
            resp = await self._raw_get(f"{origin}/robots.txt")
        except httpx.HTTPError as exc:
            logger.debug("robots_error host={} error={}", host, type(exc).__name__)
            self._robots[origin] = None
            return None

        if resp.status_code == 429:
            self._stop_host(host, "http_429", "robots.txt 429")
            self._robots[origin] = None
            return None
        if resp.status_code == 403 and not is_gov:
            self._stop_host(host, "http_403", "robots.txt 403")
            self._robots[origin] = None
            return None
        if resp.status_code == 200 and resp.text:
            parsed = RobotFileParser()
            parsed.parse(resp.text.splitlines())
            rp = parsed
            delay = parse_robots_crawl_delay(resp.text, ROBOTS_TOKEN)
            if delay is not None:
                self._set_host_delay(host, delay)
                logger.debug("robots_crawl_delay host={} delay={}", host, delay)

        self._robots[origin] = rp
        return rp

    async def fetch(self, url: str) -> tuple[str, httpx.Response | str | None]:
        """Fetch one URL politely.

        Returns ``(status, payload)`` where ``status`` is one of:
        ``"ok"``, ``"robots_disallowed"``, ``"skip"``, ``"http_403"``, ``"http_429"``,
        ``"bot_check"``, ``"login_wall"``, or ``"error"``.
        """
        host = host_of(url)
        async with self.throttle.lock(host):
            if host in self.blocked:
                skip = self.blocked[host]
                return skip.category, skip.detail

            rp = await self._robots_for(url)
            if host in self.blocked:
                skip = self.blocked[host]
                return skip.category, skip.detail

            # Government sites are public record (AGENTS.md, #2736): honour Crawl-delay, not Disallow.
            if rp is not None and not is_government_host(host) and not rp.can_fetch(ROBOTS_TOKEN, url):
                return "robots_disallowed", "robots.txt disallow"

            try:
                resp = await self._raw_get(url)
            except httpx.HTTPError as exc:
                return "error", type(exc).__name__

            if resp.status_code in BLOCK_STATUSES:
                category = "http_403" if resp.status_code == 403 else "http_429"
                self._stop_host(host, category, f"http_{resp.status_code}")
                return category, f"http_{resp.status_code}"

            if resp.status_code == 401:
                self._stop_host(host, "login_wall", "http_401")
                return "login_wall", "http_401"

            ctype = (resp.headers.get("content-type") or "").lower()
            if resp.status_code == 200 and ctype and "html" not in ctype and "xml" not in ctype:
                return "skip", ctype

            html = resp.text or ""
            hard_block = blocked_reason(resp.status_code, html, resp.headers)
            if hard_block:
                category = _detect_skip_category(resp.status_code, hard_block)
                self._stop_host(host, category, hard_block)
                return category, hard_block

            if challenge_reason(html, resp.status_code) or is_bot_check(html):
                self._stop_host(host, "bot_check", "bot_check")
                return "bot_check", "bot_check"

            if is_login_wall(html, resp.status_code):
                self._stop_host(host, "login_wall", "login_wall")
                return "login_wall", "login_wall"

            if resp.status_code != 200:
                return "error", f"http_{resp.status_code}"

            if len(resp.content) > MAX_RESPONSE_BYTES:
                return "skip", "too_large"

            return "ok", resp


class MeetingPageFinder:
    """BFS crawler that discovers meeting pages on government websites."""

    def __init__(
        self,
        fetcher: PoliteHostFetcher,
        *,
        max_pages: int = DEFAULT_MAX_PAGES,
        now_fn: Callable[[], datetime] = _utc_now,
    ) -> None:
        self.fetcher = fetcher
        self.max_pages = max(1, max_pages)
        self._now_fn = now_fn

    async def crawl_site(self, site: CandidateSite) -> SiteResult:
        seed = normalize_seed_url(site.website_url)
        host = host_of(seed)
        if not seed or not host:
            return SiteResult(
                jurisdiction_id=site.jurisdiction_id,
                website_url=site.website_url,
                host="",
                status="error",
                reason="invalid_url",
            )

        if host in self.fetcher.blocked:
            skip = self.fetcher.blocked[host]
            return SiteResult(
                jurisdiction_id=site.jurisdiction_id,
                website_url=seed,
                host=host,
                status=skip.category,
                reason=skip.detail,
            )

        visited: set[str] = set()
        queued: set[str] = {_dedup_url_key(seed)}
        queue: deque[tuple[str, str]] = deque([(seed, seed)])  # (url, found_on)
        findings: dict[str, FoundMeetingPage] = {}
        pages_fetched = 0
        robots_skipped = 0
        first_status: str | None = None
        first_reason: str | None = None

        while queue and pages_fetched < self.max_pages:
            page_url, found_on = queue.popleft()
            key = _dedup_url_key(page_url)
            if key in visited:
                continue
            visited.add(key)

            status, payload = await self.fetcher.fetch(page_url)
            if status == "robots_disallowed":
                robots_skipped += 1
                if first_status is None:
                    first_status, first_reason = status, str(payload)
                continue
            if status in ("http_403", "http_429", "bot_check", "login_wall"):
                if pages_fetched == 0:
                    first_status, first_reason = status, str(payload)
                break
            if status == "skip":
                continue
            if status != "ok" or not isinstance(payload, httpx.Response):
                if first_status is None:
                    first_status, first_reason = "error", str(payload)
                continue

            pages_fetched += 1
            if first_status is None:
                first_status, first_reason = "ok", None

            final_url = normalize_url(str(payload.url)) or page_url
            visited.add(_dedup_url_key(final_url))
            html = payload.text or ""
            now = self._now_fn()

            page_class = classify_fetched_page(html, final_url, seed)
            if page_class is not None:
                kind, platform = page_class
                _record_finding(
                    findings,
                    jurisdiction_id=site.jurisdiction_id,
                    url=final_url,
                    kind=kind,
                    platform=platform,
                    found_on=found_on,
                    found_at=now,
                )

            direct_findings, follow_links = extract_candidate_links(html, final_url, seed)
            for kind, found_url, platform in direct_findings:
                _record_finding(
                    findings,
                    jurisdiction_id=site.jurisdiction_id,
                    url=found_url,
                    kind=kind,
                    platform=platform,
                    found_on=final_url,
                    found_at=now,
                )

            for _score, link_url in follow_links:
                link_key = _dedup_url_key(link_url)
                if link_key not in visited and link_key not in queued:
                    queued.add(link_key)
                    queue.append((link_url, final_url))

        final_status = first_status or "error"
        if pages_fetched > 0:
            final_status = "ok"
            first_reason = None

        return SiteResult(
            jurisdiction_id=site.jurisdiction_id,
            website_url=seed,
            host=host,
            status=final_status,
            reason=first_reason,
            pages_fetched=pages_fetched,
            robots_skipped=robots_skipped,
            found=list(findings.values()),
        )


def build_summary(
    results: Sequence[SiteResult],
    *,
    total_candidates: int,
    elapsed_seconds: float,
    blocked_hosts: dict[str, HostSkip] | None = None,
    dry_run: bool = True,
    rows_written: int = 0,
    max_pages: int = DEFAULT_MAX_PAGES,
    min_interval_seconds: float = DEFAULT_MIN_INTERVAL_S,
    hosts_at_once: int = DEFAULT_HOSTS_AT_ONCE,
) -> dict[str, Any]:
    """Build the structured JSON summary report with honest ETA arithmetic."""
    sites_read = sum(1 for r in results if r.status == "ok")
    sites_with_meeting_page = sum(1 for r in results if r.found)
    pages_fetched = sum(r.pages_fetched for r in results)
    robots_skipped = sum(r.robots_skipped for r in results)

    counts_by_kind: Counter[str] = Counter()
    counts_by_platform: Counter[str] = Counter()
    total_found = 0
    for res in results:
        for item in res.found:
            total_found += 1
            counts_by_kind[item.kind] += 1
            if item.platform:
                counts_by_platform[item.platform] += 1

    # Merge explicit host blocks with sites that errored without populating blocked_hosts.
    skipped_map: dict[str, HostSkip] = dict(blocked_hosts or {})
    for res in results:
        if res.status in ("http_403", "http_429", "bot_check", "login_wall", "error"):
            key = res.host or res.jurisdiction_id
            if key not in skipped_map:
                skipped_map[key] = HostSkip(
                    host=res.host or res.jurisdiction_id,
                    category=res.status,
                    detail=res.reason or res.status,
                )

    skip_by_reason: Counter[str] = Counter(s.category for s in skipped_map.values())
    sites_attempted = len(results)
    elapsed_s = max(0.0, float(elapsed_seconds))
    sites_per_hour = round((sites_attempted / elapsed_s) * 3600.0, 2) if elapsed_s > 0 and sites_attempted > 0 else 0.0
    remaining = max(0, total_candidates - sites_attempted)
    if remaining == 0:
        projected_days_left: float | None = 0.0
    elif sites_per_hour > 0:
        projected_days_left = round(remaining / (sites_per_hour * 24.0), 2)
    else:
        projected_days_left = None

    return {
        "dry_run": dry_run,
        "total_candidates": total_candidates,
        "sites_selected": sites_attempted,
        "sites_read": sites_read,
        "sites_with_meeting_page": sites_with_meeting_page,
        "pages_fetched": pages_fetched,
        "pages_found_total": total_found,
        "counts_by_kind": dict(sorted(counts_by_kind.items())),
        "counts_by_platform": dict(sorted(counts_by_platform.items(), key=lambda kv: (-kv[1], kv[0]))),
        "hosts_skipped": {
            "total": len(skipped_map),
            "by_reason": dict(sorted(skip_by_reason.items())),
            "hosts": [asdict(s) for s in sorted(skipped_map.values(), key=lambda s: (s.category, s.host))],
        },
        "robots_skipped": robots_skipped,
        "elapsed_seconds": round(elapsed_s, 3),
        "sites_per_hour": sites_per_hour,
        "remaining_sites": remaining,
        "projected_days_left": projected_days_left,
        "rows_written": rows_written,
        "max_pages": max_pages,
        "min_interval_seconds": min_interval_seconds,
        "hosts_at_once": hosts_at_once,
    }


def _candidate_sql(states: Sequence[str] | None, limit: int | None) -> tuple[str, list[Any]]:
    clauses = [
        "j.website_url IS NOT NULL",
        "btrim(j.website_url) <> ''",
        "NOT EXISTS ("
        "SELECT 1 FROM public.jurisdiction_meeting_source ms "
        "WHERE ms.jurisdiction_id = j.jurisdiction_id"
        ")",
    ]
    params: list[Any] = []
    if states:
        norm_states = [s.strip().upper() for s in states if s.strip()]
        if norm_states:
            clauses.append("upper(j.state_code) = ANY(%s)")
            params.append(norm_states)
    where_sql = " AND ".join(clauses)
    sql = (
        "SELECT j.jurisdiction_id, j.name, j.state_code, j.website_url, j.population "
        "FROM public.jurisdictions j "
        f"WHERE {where_sql} "
        "ORDER BY j.population DESC NULLS LAST, j.jurisdiction_id"
    )
    if limit and limit > 0:
        sql += " LIMIT %s"
        params.append(limit)
    return sql, params


def _total_candidates_sql(states: Sequence[str] | None) -> tuple[str, list[Any]]:
    clauses = [
        "j.website_url IS NOT NULL",
        "btrim(j.website_url) <> ''",
        "NOT EXISTS ("
        "SELECT 1 FROM public.jurisdiction_meeting_source ms "
        "WHERE ms.jurisdiction_id = j.jurisdiction_id"
        ")",
    ]
    params: list[Any] = []
    if states:
        norm_states = [s.strip().upper() for s in states if s.strip()]
        if norm_states:
            clauses.append("upper(j.state_code) = ANY(%s)")
            params.append(norm_states)
    return f"SELECT count(*) FROM public.jurisdictions j WHERE {' AND '.join(clauses)}", params


def load_candidates(
    conn: Any,
    *,
    states: Sequence[str] | None = None,
    limit: int | None = None,
) -> tuple[list[CandidateSite], int]:
    """Load candidate governments (biggest population first) and the full remaining count."""
    count_sql, count_params = _total_candidates_sql(states)
    cand_sql, cand_params = _candidate_sql(states, limit)
    with conn.cursor() as cur:
        cur.execute(count_sql, count_params)
        total = int(cur.fetchone()[0])
        cur.execute(cand_sql, cand_params)
        rows = cur.fetchall()
    sites = [
        CandidateSite(
            jurisdiction_id=row[0],
            name=row[1],
            state_code=row[2],
            website_url=row[3],
            population=int(row[4]) if row[4] is not None else None,
        )
        for row in rows
    ]
    return sites, total


def record_meeting_links_from_site_read(
    conn: Any,
    jurisdiction_id: str,
    site_url: str,
    meeting_links: Sequence[tuple[str, str]],
) -> int:
    """Persist ``SiteRead.meeting_links`` into ``bronze.bronze_meeting_page_found`` as ``kind='platform'`` (#5154)."""
    if not meeting_links:
        return 0
    now = datetime.now(UTC)
    findings = [
        FoundMeetingPage(
            jurisdiction_id=jurisdiction_id,
            url=url,
            kind="platform",
            platform=platform,
            found_on=site_url,
            found_at=now,
        )
        for platform, url in meeting_links
        if platform and url
    ]
    if not findings:
        return 0
    return upsert_findings(conn, findings)


def has_recent_platform_meetings(
    conn: Any,
    jurisdiction_id: str,
    *,
    days: int = 30,
    min_dates: int = 2,
) -> bool:
    """True when ``bronze.bronze_platform_meeting`` has meetings on ``min_dates``+ distinct dates in the last ``days`` days (#5154)."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(DISTINCT meeting_date)
            FROM bronze.bronze_platform_meeting
            WHERE jurisdiction_id = %s
              AND meeting_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
              AND meeting_date <= CURRENT_DATE
            """,
            (jurisdiction_id, days),
        )
        row = cur.fetchone()
    return bool(row and int(row[0] or 0) >= min_dates)


def platform_targets_from_links(rows: Sequence[dict[str, Any]]) -> list[Any]:
    """Convert recorded ``(jurisdiction_id, state_code, platform, url)`` links into readable ``PortalTarget``s (#5154)."""
    from scrapers.platforms.discover import survey_targets

    targets = survey_targets(rows)
    for t in targets:
        t.found_via = "discover_website"
    return targets


def read_discovered_platform_links(
    rows: Sequence[dict[str, Any]],
    *,
    dsn: str | None = None,
    since_days: int = 45,
    apply: bool = True,
    concurrency: int = 8,
) -> dict[str, Any]:
    """Read readable platform links discovered during website reads, one request at a time per host (#5154)."""
    import asyncio
    from datetime import date, timedelta

    targets = platform_targets_from_links(rows)
    if not targets:
        return {"portals": 0, "meetings": 0}

    from scrapers.platforms.http import PoliteClient
    from scrapers.platforms.run import build_parser, read_targets, summarize
    from scrapers.platforms.store import PlatformStore

    since = date.today() - timedelta(days=since_days)
    argv = ["--since", since.isoformat(), "--concurrency", str(concurrency)]
    if apply:
        argv.append("--apply")
    if dsn:
        argv += ["--dsn", dsn]
    ns = build_parser().parse_args(argv)

    async def _run(store: Any) -> dict[str, Any]:
        async with PoliteClient(min_interval_s=ns.min_interval) as http:
            results = await read_targets(http, targets, ns, store, concurrency=concurrency)
        return summarize(results)

    store = PlatformStore(dsn) if apply else None
    try:
        if store is not None:
            store.ensure_tables()
        return asyncio.run(_run(store))
    finally:
        if store is not None:
            store.close()


def upsert_findings(conn: Any, findings: Sequence[FoundMeetingPage]) -> int:
    """Create ``bronze.bronze_meeting_page_found`` if missing and upsert ``findings``."""
    with conn.cursor() as cur:
        cur.execute(_DDL)
        if not findings:
            conn.commit()
            return 0
        deduped: dict[tuple[str, str], FoundMeetingPage] = {}
        for item in findings:
            key = (item.jurisdiction_id, item.url)
            existing = deduped.get(key)
            if existing is None or _KIND_PRIORITY[item.kind] < _KIND_PRIORITY[existing.kind]:
                deduped[key] = item
        values = [
            (f.jurisdiction_id, f.url, f.kind, f.platform, f.found_on, f.found_at)
            for f in deduped.values()
        ]
        try:
            import psycopg2.extras

            psycopg2.extras.execute_values(
                cur,
                f"""
                INSERT INTO {TABLE} (jurisdiction_id, url, kind, platform, found_on, found_at)
                VALUES %s
                ON CONFLICT (jurisdiction_id, url) DO UPDATE SET
                    kind     = EXCLUDED.kind,
                    platform = EXCLUDED.platform,
                    found_on = EXCLUDED.found_on,
                    found_at = EXCLUDED.found_at
                """,
                values,
                page_size=500,
            )
        except ImportError:
            cur.executemany(
                f"""
                INSERT INTO {TABLE} (jurisdiction_id, url, kind, platform, found_on, found_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (jurisdiction_id, url) DO UPDATE SET
                    kind     = EXCLUDED.kind,
                    platform = EXCLUDED.platform,
                    found_on = EXCLUDED.found_on,
                    found_at = EXCLUDED.found_at
                """,
                values,
            )
    conn.commit()
    return len(values)


async def run_find(
    candidates: Sequence[CandidateSite],
    *,
    hosts_at_once: int = DEFAULT_HOSTS_AT_ONCE,
    max_pages: int = DEFAULT_MAX_PAGES,
    min_interval: float = DEFAULT_MIN_INTERVAL_S,
    total_candidates: int | None = None,
    apply: bool = False,
    conn: Any = None,
    client: httpx.AsyncClient | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    now_fn: Callable[[], datetime] = _utc_now,
) -> tuple[list[SiteResult], dict[str, Any]]:
    """Run the meeting page finder across ``candidates`` (grouped by host)."""
    start = clock()
    total = total_candidates if total_candidates is not None else len(candidates)

    # Group candidates by normalized host while preserving population-first ordering.
    grouped: dict[str, list[CandidateSite]] = defaultdict(list)
    host_order: list[str] = []
    for site in candidates:
        h = host_of(normalize_seed_url(site.website_url)) or f"__invalid__:{site.jurisdiction_id}"
        if h not in grouped:
            host_order.append(h)
        grouped[h].append(site)

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            timeout=DEFAULT_TIMEOUT_S,
            follow_redirects=True,
        )
    assert client is not None

    results_by_id: dict[str, SiteResult] = {}
    sem = asyncio.Semaphore(max(1, hosts_at_once))
    fetcher = PoliteHostFetcher(
        client,
        min_interval=min_interval,
        clock=clock,
        sleep=sleep,
    )
    finder = MeetingPageFinder(fetcher, max_pages=max_pages, now_fn=now_fn)

    async def worker(host_key: str) -> None:
        async with sem:
            for site in grouped[host_key]:
                results_by_id[site.jurisdiction_id] = await finder.crawl_site(site)

    try:
        await asyncio.gather(*(worker(h) for h in host_order))
    finally:
        if own_client:
            await client.aclose()

    ordered_results = [results_by_id[s.jurisdiction_id] for s in candidates]
    all_findings = [item for res in ordered_results for item in res.found]
    rows_written = 0
    if apply:
        if conn is None:
            raise ValueError("apply=True requires a database connection")
        rows_written = upsert_findings(conn, all_findings)

    elapsed = max(0.0, clock() - start)
    summary = build_summary(
        ordered_results,
        total_candidates=total,
        elapsed_seconds=elapsed,
        blocked_hosts=fetcher.blocked,
        dry_run=not apply,
        rows_written=rows_written,
        max_pages=max_pages,
        min_interval_seconds=min_interval,
        hosts_at_once=hosts_at_once,
    )
    return ordered_results, summary


def _parse_states(raw: Sequence[str] | None) -> list[str]:
    if not raw:
        return []
    out: list[str] = []
    for item in raw:
        for part in item.split(","):
            code = part.strip().upper()
            if code and code not in out:
                out.append(code)
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scrapers.meeting_pages.find",
        description=(
            "Find agendas, minutes, meeting calendars, iCal feeds, and known meeting platforms "
            "on government websites with no meeting page on record (#4446). Dry-run by default."
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of candidate government websites to inspect (biggest population first).",
    )
    parser.add_argument(
        "--states",
        nargs="+",
        default=None,
        help="Filter candidate governments by 2-letter state code(s), space- or comma-separated (e.g. --states AL TN).",
    )
    parser.add_argument(
        "--hosts-at-once",
        type=int,
        default=DEFAULT_HOSTS_AT_ONCE,
        help=f"Maximum number of different hosts to read concurrently (default: {DEFAULT_HOSTS_AT_ONCE}).",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help=f"Maximum number of pages to fetch per website (default: {DEFAULT_MAX_PAGES}).",
    )
    parser.add_argument(
        "--min-interval",
        type=float,
        default=DEFAULT_MIN_INTERVAL_S,
        help=f"Minimum seconds between requests to the same host (default: {DEFAULT_MIN_INTERVAL_S}).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help=f"Create (if missing) and upsert discovered pages into {TABLE}. Without this flag, runs dry.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.min_interval < 0:
        parser.error("--min-interval must be >= 0")
    if args.max_pages < 1:
        parser.error("--max-pages must be >= 1")
    if args.hosts_at_once < 1:
        parser.error("--hosts-at-once must be >= 1")
    if args.min_interval < DEFAULT_MIN_INTERVAL_S:
        logger.warning(
            "min_interval={}s is below AGENTS.md recommendation of {}s per host",
            args.min_interval,
            DEFAULT_MIN_INTERVAL_S,
        )

    states = _parse_states(args.states)
    import psycopg2

    from scrapers.discovery.survey_meeting_sources import warehouse_dsn

    dsn = warehouse_dsn()
    conn = psycopg2.connect(dsn)
    try:
        candidates, total_candidates = load_candidates(conn, states=states, limit=args.limit)
        logger.info(
            "loaded {} candidate sites ({} total remaining) dry_run={} states={}",
            len(candidates),
            total_candidates,
            not args.apply,
            states or "ALL",
        )
        _results, summary = asyncio.run(
            run_find(
                candidates,
                hosts_at_once=args.hosts_at_once,
                max_pages=args.max_pages,
                min_interval=args.min_interval,
                total_candidates=total_candidates,
                apply=args.apply,
                conn=conn if args.apply else None,
            )
        )
    finally:
        conn.close()

    sys.stdout.write(json.dumps(summary, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
