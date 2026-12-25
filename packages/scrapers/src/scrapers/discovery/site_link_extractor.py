"""One-hop internal link crawler and expanded meeting-platform / agenda extractor.

Fetches a government's homepage once, ranks internal meeting/agenda/video links,
follows a small polite cap of top internal pages on the same host (pacing
requests, honouring robots.txt / Crawl-delay, stopping on 403/429/bot checks),
and records fetch errors instead of swallowing them.
"""

from __future__ import annotations

import asyncio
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

# Marketing roots and code-only hosts that should NOT count as meeting portals.
_EXCLUDED_VENDOR_HOSTS = frozenset({
    "civicplus.com",
    "granicus.com",
    "municode.com",
    "powerdms.com",
    "boarddocs.com",
    "boardbook.org",
    "eboardsolutions.com",
    "primegov.com",
    "swagit.com",
    "cablecast.tv",
    "boxcast.tv",
    "townhallstreams.com",
})

# Non-YouTube video platforms (also tracked in MEETING_VENDOR_DOMAINS only for vendors that host agendas).
_VIDEO_ONLY_VENDORS = frozenset({"boxcast", "townhallstreams"})

# Same-host URL paths that directly denote a meeting / agenda portal (segment-bounded).
_INTERNAL_PORTAL_PATH_RE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?:^|/)agendacenter(?:/|$)", re.IGNORECASE), "civicplus_agendacenter"),
    (re.compile(r"(?:^|/)documentcenter(?:/|$)", re.IGNORECASE), "civicplus_documentcenter"),
    (re.compile(r"(?:^|/)legistar(?:/|$)", re.IGNORECASE), "legistar"),
)

# Keywords ranked by likelihood that an internal page links to meeting records (word-bounded).
_MEETING_LINK_WEIGHTS: tuple[tuple[re.Pattern[str], int], ...] = tuple(
    (re.compile(rf"(?:^|[^a-z0-9]){re.escape(kw)}(?:s)?(?:$|[^a-z0-9])", re.IGNORECASE), weight)
    for kw, weight in (
        ("agenda", 5),
        ("minute", 5),
        ("agendacenter", 6),
        ("meeting", 4),
        ("council", 3),
        ("board", 3),
        ("watch", 3),
        ("video", 3),
        ("live", 2),
        ("livestream", 3),
        ("stream", 2),
        ("document", 2),
        ("packet", 2),
        ("archive", 2),
        ("public-hearing", 3),
        ("transparency", 1),
        ("record", 1),
    )
)

_SKIP_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".css", ".js", ".zip", ".mp4", ".mp3", ".wav", ".doc", ".docx",
    ".xls", ".xlsx", ".ppt", ".pptx",
)

_AGENDA_DOC_WORD_RE = re.compile(r"\b(agenda|minutes|packet|meeting|council|board)\b", re.IGNORECASE)
_CODE_LIBRARY_PATH_RE = re.compile(r"/(?:code_of_ordinances|codes/|ordinances/)", re.IGNORECASE)
MAX_PDF_AGENDAS = 40
DEFAULT_REQUEST_DELAY_S = 0.5


def _host_matches(host: str, domain: str) -> bool:
    """True when ``host`` equals ``domain`` or is a strict subdomain of ``domain``."""
    return host == domain or host.endswith(f".{domain}")


def _normalize_host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def _dedup_key(url: str) -> str:
    parsed = urlparse(url)
    host = _normalize_host(url)
    path = parsed.path.rstrip("/") or "/"
    return f"{host}{path}?{parsed.query}" if parsed.query else f"{host}{path}"


def _score_internal_link(href: str, text: str) -> int:
    haystack = f"{href} {text}"
    score = 0
    for rx, weight in _MEETING_LINK_WEIGHTS:
        if rx.search(haystack):
            score += weight
    return score


def _match_vendor(url: str) -> str | None:
    parsed = urlparse(url)
    host = _normalize_host(url)
    path = (parsed.path or "").lower()
    for domain, code in MEETING_VENDOR_DOMAINS.items():
        if _host_matches(host, domain):
            # Ignore bare marketing roots (e.g. www.civicplus.com footer credits).
            if host == domain and host in _EXCLUDED_VENDOR_HOSTS and path in ("", "/"):
                return None
            # Municode code-of-ordinances libraries are laws, not meeting portals.
            if code == "municode" and (host == "library.municode.com" or _CODE_LIBRARY_PATH_RE.search(path)):
                return None
            # PowerDMS: only public meeting libraries, not general policy/form pages.
            if code == "powerdms" and "meeting" not in path and "agenda" not in path and "public" not in path:
                return None
            return code
    for rx, code in _INTERNAL_PORTAL_PATH_RE:
        if rx.search(path):
            return code
    return None


def _is_youtube_url(url: str) -> bool:
    host = _normalize_host(url)
    return _host_matches(host, "youtube.com") or _host_matches(host, "youtu.be")


def _match_other_video(url: str) -> str | None:
    parsed = urlparse(url)
    host = _normalize_host(url)
    path = (parsed.path or "").lower()
    for v_host, v_name in (
        ("vimeo.com", "vimeo"),
        ("archive.org", "archive.org"),
        ("boxcast.tv", "boxcast"),
        ("townhallstreams.com", "townhallstreams"),
    ):
        if _host_matches(host, v_host):
            return v_name
    if _host_matches(host, "zoomgov.com") or (_host_matches(host, "zoom.us") and path.startswith("/rec/")):
        return "zoom"
    return None


def extract_site_links(page_url: str, html: str, *, method: str = "homepage_scrape") -> dict[str, Any]:
    """Parse one HTML page and classify meeting platforms, agenda portals, video links, and internal follow-ups."""
    base_host = _normalize_host(page_url)
    base_key = _dedup_key(page_url)
    soup = BeautifulSoup(html or "", "html.parser")

    internal_scored: dict[str, tuple[int, str]] = {}
    internal_keys: set[str] = set()
    platforms: dict[str, dict[str, Any]] = {}
    agendas: dict[str, dict[str, Any]] = {}
    pdf_count = 0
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
        link_host = _normalize_host(full_url)

        # YouTube links found on the page (strict host check).
        if _is_youtube_url(full_url) and full_url not in seen_yt:
            seen_yt.add(full_url)
            youtube_links.append(full_url)

        # Non-YouTube video platforms (strict host check).
        v_name = _match_other_video(full_url)
        if v_name:
            other_video.setdefault(
                full_url,
                {"platform": v_name, "url": full_url, "discovery_method": method, "found_on": page_url},
            )

        # Meeting vendor portals (external domains or CivicPlus/Legistar paths).
        vendor = _match_vendor(full_url)
        if vendor:
            platforms.setdefault(
                full_url,
                {"type": vendor, "url": full_url, "detected_on": page_url, "method": method},
            )
            # Avoid triple-counting video-only vendors as agenda portals.
            if vendor not in _VIDEO_ONLY_VENDORS:
                agendas.setdefault(
                    full_url,
                    {"url": full_url, "link_text": text, "vendor": vendor, "discovery_method": method, "found_on": page_url},
                )
            continue

        # On-site agenda / minutes PDF documents (cap PDFs only, never vendor portals).
        if parsed.path.lower().endswith(".pdf") and _AGENDA_DOC_WORD_RE.search(f"{text} {parsed.path}"):
            if pdf_count < MAX_PDF_AGENDAS and full_url not in agendas:
                agendas[full_url] = {
                    "url": full_url,
                    "link_text": text,
                    "vendor": "pdf",
                    "discovery_method": method,
                    "found_on": page_url,
                }
                pdf_count += 1
            continue

        # Candidate same-host pages for polite one-hop follow-up.
        if link_host == base_host and not parsed.path.lower().endswith(_SKIP_EXTENSIONS):
            clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if parsed.query:
                clean = f"{clean}?{parsed.query}"
            key = _dedup_key(clean)
            if key == base_key or key in internal_keys:
                continue
            score = _score_internal_link(parsed.path, text)
            if score >= 3:
                internal_keys.add(key)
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


def _unpack_fetch_result(
    raw: tuple[Any, ...],
    requested_url: str,
) -> tuple[int | None, str, str | None, str]:
    """Accept legacy 3-tuple or canonical 4-tuple ``(status, html, err, final_url)``."""
    if len(raw) == 4:
        status, html, err, final_url = raw
        return status, html, err, final_url or requested_url
    status, html, err = raw
    return status, html, err, requested_url


async def fetch_site_pages_and_extract(
    homepage_url: str,
    fetch_fn: Callable[[str], Coroutine[Any, Any, tuple[Any, ...]]],
    *,
    max_follow: int = 4,
    delay_s: float = DEFAULT_REQUEST_DELAY_S,
    allow_fn: Callable[[str], Coroutine[Any, Any, bool]] | None = None,
) -> dict[str, Any]:
    """Fetch ``homepage_url`` once, follow up to ``max_follow`` top internal meeting pages, and merge finds.

    ``fetch_fn(url)`` returns ``(status_code, html_text, error_message)`` or
    ``(status_code, html_text, error_message, final_url)``.
    Stops immediately on HTTP ``403``/``429`` or error messages marking a blocked/bot-check page.
    """
    errors: list[dict[str, str]] = []
    pages_fetched: list[str] = []

    if allow_fn is not None and not await allow_fn(homepage_url):
        errors.append({"url": homepage_url, "error": "disallowed by robots.txt", "stage": "homepage"})
        return {
            "pages_fetched": pages_fetched,
            "meeting_platforms": [],
            "agenda_portals": [],
            "other_video": [],
            "youtube_links": [],
            "errors": errors,
        }

    status, html, err, final_home = _unpack_fetch_result(await fetch_fn(homepage_url), homepage_url)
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

    pages_fetched.append(final_home)
    home = extract_site_links(final_home, html, method="homepage_scrape")

    platforms_by_url: dict[str, dict[str, Any]] = {p["url"]: p for p in home["meeting_platforms"]}
    agendas_by_url: dict[str, dict[str, Any]] = {a["url"]: a for a in home["agenda_portals"]}
    pdf_count = sum(1 for a in agendas_by_url.values() if a.get("vendor") == "pdf")
    video_by_url: dict[str, dict[str, Any]] = {v["url"]: v for v in home["other_video"]}
    yt_seen: set[str] = set(home["youtube_links"])
    youtube_links: list[str] = list(home["youtube_links"])

    for sub_url in home["internal_meeting_pages"][: max(0, max_follow)]:
        if allow_fn is not None and not await allow_fn(sub_url):
            errors.append({"url": sub_url, "error": "disallowed by robots.txt", "stage": "internal_link"})
            continue

        if delay_s > 0:
            await asyncio.sleep(delay_s)

        s_status, s_html, s_err, final_sub = _unpack_fetch_result(await fetch_fn(sub_url), sub_url)
        if s_err or not s_status or s_status >= 400:
            errors.append({
                "url": sub_url,
                "error": s_err or f"HTTP {s_status}",
                "stage": "internal_link",
            })
            # Stop crawling this host immediately on 403, 429, or bot/CAPTCHA block.
            if s_status in (403, 429) or (s_err and "blocked" in s_err.lower()):
                logger.debug("Stopping internal crawl for {} after {}", final_home, s_err or f"HTTP {s_status}")
                break
            continue

        pages_fetched.append(final_sub)
        sub = extract_site_links(final_sub, s_html, method="internal_link_scrape")
        for p in sub["meeting_platforms"]:
            platforms_by_url.setdefault(p["url"], p)
        for a in sub["agenda_portals"]:
            if a.get("vendor") == "pdf":
                if pdf_count < MAX_PDF_AGENDAS and a["url"] not in agendas_by_url:
                    agendas_by_url[a["url"]] = a
                    pdf_count += 1
            else:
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
