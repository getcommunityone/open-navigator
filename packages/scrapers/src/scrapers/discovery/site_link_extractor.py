"""One-hop internal link crawler and expanded meeting-platform / agenda extractor.

Fetches a government's homepage once, ranks internal meeting/agenda/video links,
follows a small polite cap of top internal pages on the same host, and records
fetch errors instead of swallowing them.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Coroutine
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

# Full public-meeting vendor list permitted under AGENTS.md.
MEETING_VENDOR_DOMAINS: dict[str, str] = {
    "legistar.com": "legistar",
    "granicus.com": "granicus",
    "civicclerk.com": "civicclerk",
    "civicplus.com": "civicplus",
    "iqm2.com": "iqm2",
    "swagit.com": "swagit",
    "civicweb.net": "civicweb",
    "escribemeetings.com": "escribe",
    "primegov.com": "primegov",
    "boarddocs.com": "boarddocs",
    "boardbook.org": "boardbook",
    "eboardsolutions.com": "eboard",
    "powerdms.com": "powerdms",
    "municode.com": "municode",
    "cablecast.tv": "cablecast",
    "novusagenda.com": "novusagenda",
    "suiteonemedia.com": "suiteone",
    "townhallstreams.com": "townhallstreams",
    "boxcast.tv": "boxcast",
}

# Same-host URL paths that directly denote a meeting / agenda portal.
INTERNAL_PORTAL_PATHS: tuple[tuple[str, str], ...] = (
    ("/agendacenter", "civicplus_agendacenter"),
    ("/documentcenter", "civicplus_documentcenter"),
    ("/legistar/", "legistar"),
)

# Keywords ranked by likelihood that an internal page links to meeting records.
_MEETING_LINK_WEIGHTS: tuple[tuple[str, int], ...] = (
    ("agenda", 5),
    ("minutes", 5),
    ("agendacenter", 6),
    ("meeting", 4),
    ("council", 3),
    ("board", 3),
    ("watch", 3),
    ("video", 3),
    ("live", 2),
    ("stream", 2),
    ("document", 2),
    ("packet", 2),
    ("archive", 2),
    ("public-hearing", 3),
    ("transparency", 1),
    ("record", 1),
)

_SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".css", ".js", ".zip", ".mp4", ".mp3", ".wav", ".doc", ".docx",
    ".xls", ".xlsx", ".ppt", ".pptx",
)

_YOUTUBE_RE = re.compile(r"(?:youtube\.com|youtu\.be)/", re.IGNORECASE)
_AGENDA_DOC_WORD_RE = re.compile(r"(agenda|minutes|packet|meeting|council|board)", re.IGNORECASE)


def _normalize_host(url: str) -> str:
    host = (urlparse(url).netloc or "").lower()
    host = host.removeprefix("www.")
    return host


def _score_internal_link(href: str, text: str) -> int:
    haystack = f"{href} {text}".lower()
    score = 0
    for kw, weight in _MEETING_LINK_WEIGHTS:
        if kw in haystack:
            score += weight
    return score


def _match_vendor(url: str) -> str | None:
    lower = url.lower()
    host = _normalize_host(url)
    for domain, code in MEETING_VENDOR_DOMAINS.items():
        if host == domain or host.endswith(f".{domain}"):
            return code
    for path_frag, code in INTERNAL_PORTAL_PATHS:
        if path_frag in lower:
            return code
    return None


def extract_site_links(page_url: str, html: str, *, method: str = "homepage_scrape") -> dict[str, Any]:
    """Parse one HTML page and classify meeting platforms, agenda portals, video links, and internal follow-ups."""
    base_host = _normalize_host(page_url)
    soup = BeautifulSoup(html or "", "html.parser")

    internal_scored: dict[str, tuple[int, str]] = {}
    platforms: dict[str, dict[str, Any]] = {}
    agendas: dict[str, dict[str, Any]] = {}
    other_video: dict[str, dict[str, Any]] = {}
    youtube_links: list[str] = []
    seen_yt: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        raw_href = (anchor.get("href") or "").strip()
        if not raw_href or raw_href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full_url = urljoin(page_url, raw_href)
        parsed = urlparse(full_url)
        if parsed.scheme not in ("http", "https"):
            continue
        text = " ".join((anchor.get_text() or "").split())[:120]
        lower_url = full_url.lower()
        link_host = _normalize_host(full_url)

        # YouTube links found on the page (channel, handle, or watch links).
        if _YOUTUBE_RE.search(lower_url) and full_url not in seen_yt:
            seen_yt.add(full_url)
            youtube_links.append(full_url)

        # Non-YouTube video platforms.
        for v_host, v_name in (
            ("vimeo.com", "vimeo"),
            ("archive.org", "archive.org"),
            ("boxcast.tv", "boxcast"),
            ("townhallstreams.com", "townhallstreams"),
        ):
            if link_host == v_host or link_host.endswith(f".{v_host}"):
                other_video.setdefault(
                    full_url,
                    {"platform": v_name, "url": full_url, "discovery_method": method, "found_on": page_url},
                )
        if "zoom.us/rec/" in lower_url or link_host.endswith("zoomgov.com"):
            other_video.setdefault(
                full_url,
                {"platform": "zoom", "url": full_url, "discovery_method": method, "found_on": page_url},
            )

        # Meeting vendor portals (external domains or CivicPlus/Legistar paths).
        vendor = _match_vendor(full_url)
        if vendor:
            platforms.setdefault(
                full_url,
                {"type": vendor, "url": full_url, "detected_on": page_url, "method": method},
            )
            agendas.setdefault(
                full_url,
                {"url": full_url, "link_text": text, "vendor": vendor, "discovery_method": method, "found_on": page_url},
            )
            continue

        # On-site agenda / minutes PDF documents.
        if parsed.path.lower().endswith(".pdf") and _AGENDA_DOC_WORD_RE.search(f"{text} {parsed.path}"):
            if len(agendas) < 40:
                agendas.setdefault(
                    full_url,
                    {"url": full_url, "link_text": text, "vendor": "pdf", "discovery_method": method, "found_on": page_url},
                )
            continue

        # Candidate same-host pages for polite one-hop follow-up.
        if link_host == base_host and not parsed.path.lower().endswith(_SKIP_EXTENSIONS):
            clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if parsed.query:
                clean = f"{clean}?{parsed.query}"
            if clean.rstrip("/") == page_url.rstrip("/"):
                continue
            score = _score_internal_link(parsed.path, text)
            if score >= 3:
                prev = internal_scored.get(clean)
                if not prev or score > prev[0]:
                    internal_scored[clean] = (score, text)

    top_internal = [
        url for url, _ in sorted(internal_scored.items(), key=lambda item: item[1][0], reverse=True)
    ][:8]

    return {
        "internal_meeting_pages": top_internal,
        "meeting_platforms": list(platforms.values()),
        "agenda_portals": list(agendas.values()),
        "other_video": list(other_video.values()),
        "youtube_links": youtube_links,
    }


async def fetch_site_pages_and_extract(
    homepage_url: str,
    fetch_fn: Callable[[str], Coroutine[Any, Any, tuple[int | None, str, str | None]]],
    *,
    max_follow: int = 4,
) -> dict[str, Any]:
    """Fetch ``homepage_url`` once, follow up to ``max_follow`` top internal meeting pages, and merge finds.

    ``fetch_fn(url)`` returns ``(status_code, html_text, error_message)``.
    """
    errors: list[dict[str, str]] = []
    pages_fetched: list[str] = []

    status, html, err = await fetch_fn(homepage_url)
    if err or not status or status >= 400:
        errors.append({
            "url": homepage_url,
            "error": err or f"HTTP {status}",
            "stage": "homepage",
        })
        return {
            "pages_fetched": pages_fetched,
            "meeting_platforms": [],
            "agenda_portals": [],
            "other_video": [],
            "youtube_links": [],
            "errors": errors,
        }

    pages_fetched.append(homepage_url)
    home = extract_site_links(homepage_url, html, method="homepage_scrape")

    platforms_by_url: dict[str, dict[str, Any]] = {p["url"]: p for p in home["meeting_platforms"]}
    agendas_by_url: dict[str, dict[str, Any]] = {a["url"]: a for a in home["agenda_portals"]}
    video_by_url: dict[str, dict[str, Any]] = {v["url"]: v for v in home["other_video"]}
    yt_seen: set[str] = set(home["youtube_links"])
    youtube_links: list[str] = list(home["youtube_links"])

    for sub_url in home["internal_meeting_pages"][: max(0, max_follow)]:
        s_status, s_html, s_err = await fetch_fn(sub_url)
        if s_err or not s_status or s_status >= 400:
            errors.append({
                "url": sub_url,
                "error": s_err or f"HTTP {s_status}",
                "stage": "internal_link",
            })
            # Respect 403/429 immediately: stop crawling this host.
            if s_status in (403, 429):
                logger.debug("Stopping internal crawl for {} after HTTP {}", homepage_url, s_status)
                break
            continue

        pages_fetched.append(sub_url)
        sub = extract_site_links(sub_url, s_html, method="internal_link_scrape")
        for p in sub["meeting_platforms"]:
            platforms_by_url.setdefault(p["url"], p)
        for a in sub["agenda_portals"]:
            if len(agendas_by_url) < 40:
                agendas_by_url.setdefault(a["url"], a)
        for v in sub["other_video"]:
            video_by_url.setdefault(v["url"], v)
        for yt in sub["youtube_links"]:
            if yt not in yt_seen:
                yt_seen.add(yt)
                youtube_links.append(yt)

    return {
        "pages_fetched": pages_fetched,
        "meeting_platforms": list(platforms_by_url.values()),
        "agenda_portals": list(agendas_by_url.values()),
        "other_video": list(video_by_url.values()),
        "youtube_links": youtube_links,
        "errors": errors,
    }
