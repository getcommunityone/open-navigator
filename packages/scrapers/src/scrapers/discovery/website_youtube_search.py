"""
Search for YouTube channels on jurisdiction websites using DuckDuckGo Instant Answer API.

DuckDuckGo's free API works better than Google for this use case:
- No JavaScript rendering required
- Not aggressively blocked
- Returns structured results quickly
- Supports site: queries for finding channels linked from the jurisdiction's website
"""

from __future__ import annotations

import logging
import re
from typing import Sequence
from urllib.parse import urlparse

import requests

from scrapers.discovery.http_fetch import USER_AGENT as _USER_AGENT

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

logger = logging.getLogger(__name__)

_TIMEOUT_S = 10

# Common paths to try when looking for YouTube links (CivicPlus sites often use /youtube).
_COMMON_PATHS = (
    "",  # Homepage
    "/youtube",
    "/about",
    "/media",
    "/government",
    "/meetings",
    "/video",
)

# youtube.com/{slug} without @/channel/ — legacy custom channel URLs (e.g. /augustagagov).
_LEGACY_CHANNEL_SLUG = re.compile(
    r"^(?:https?://)?(?:www\.)?youtube\.com/([A-Za-z0-9_-]+)/?$",
    re.IGNORECASE,
)
_RESERVED_YT_PATHS = frozenset(
    {
        "watch",
        "playlist",
        "feed",
        "results",
        "shorts",
        "live",
        "gaming",
        "channel",
        "c",
        "user",
        "about",
        "account",
        "redirect",
        "embed",
        "attribution_link",
    }
)


def _extract_domain(website_url: str) -> str:
    """Extract domain from full URL. e.g. https://example.gov -> example.gov"""
    if not website_url:
        return ""
    try:
        parsed = urlparse(website_url)
        domain = parsed.netloc or parsed.path
        # Remove www. prefix
        domain = re.sub(r"^www\.", "", domain).lower()
        return domain.strip()
    except Exception:
        return ""


def _extract_youtube_urls_from_html(html: str) -> list[str]:
    """Extract YouTube channel URLs from HTML."""
    if not html:
        return []

    urls = []
    seen = set()

    if BeautifulSoup:
        try:
            soup = BeautifulSoup(html, "html.parser")
            # Find all links
            for link in soup.find_all("a", href=True):
                href = link.get("href", "").strip()
                if "youtube.com" in href.lower():
                    normalized = _normalize_youtube_url(href)
                    if normalized and normalized not in seen:
                        seen.add(normalized)
                        urls.append(normalized)
        except Exception:
            pass

    # Regex fallback (always run for robustness)
    pattern = re.compile(
        r'(?:href=)?["\']?(https?://(?:www\.)?youtube\.com/(?:@[A-Za-z0-9_-]+|c/[A-Za-z0-9_-]+|channel/[A-Za-z0-9_-]+|user/[A-Za-z0-9_-]+|[A-Za-z0-9_-]+))["\']?',
        re.IGNORECASE,
    )
    for match in pattern.finditer(html):
        raw = match.group(1).rstrip("/")
        normalized = _normalize_youtube_url(raw if raw.startswith("http") else f"https://www.youtube.com/{raw.lstrip('/')}")
        if normalized and normalized not in seen:
            seen.add(normalized)
            urls.append(normalized)

    return urls


def _normalize_youtube_url(url: str) -> str | None:
    """Normalize and validate a YouTube URL."""
    if not url:
        return None

    url = url.strip()
    if not url.startswith("http"):
        url = f"https://{url.lstrip('/')}"

    # Modern @handle, channel/, c/, user/
    match = re.search(
        r"(?:https?://)?(?:www\.)?youtube\.com/(@[A-Za-z0-9_-]+|c/[A-Za-z0-9_-]+|channel/[A-Za-z0-9_-]+|user/[A-Za-z0-9_-]+)",
        url,
        re.IGNORECASE,
    )
    if match:
        return f"https://www.youtube.com/{match.group(1)}"

    # Legacy custom slug (youtube.com/augustagagov → @augustagagov)
    legacy = _LEGACY_CHANNEL_SLUG.match(url)
    if legacy:
        slug = legacy.group(1)
        if slug.lower() not in _RESERVED_YT_PATHS and not slug.startswith("@"):
            return f"https://www.youtube.com/@{slug}"

    return None


def _extract_youtube_urls_from_text(text: str) -> list[str]:
    """Extract YouTube URLs from text."""
    urls = []
    pattern = re.compile(
        r"(?:https?://)?(?:www\.)?youtube\.com/(?:@[A-Za-z0-9_-]+|c/[A-Za-z0-9_-]+|channel/[A-Za-z0-9_-]+|user/[A-Za-z0-9_-]+|[A-Za-z0-9_-]+)",
        re.IGNORECASE,
    )
    for match in pattern.finditer(text):
        url = match.group(0)
        if not url.startswith("http"):
            url = "https://" + url
        normalized = _normalize_youtube_url(url)
        if normalized:
            urls.append(normalized)
    return urls


def crawl_website_for_youtube(
    website_url: str,
    *,
    session: requests.Session | None = None,
    max_pages: int = 5,
) -> list[str]:
    """
    Crawl jurisdiction website for YouTube channel links.

    Tries common paths and extracts YouTube URLs found in the HTML.
    Returns list of unique YouTube channel URLs.
    """
    if not website_url:
        return []

    sess = session or requests.Session()
    sess.headers["User-Agent"] = _USER_AGENT
    sess.verify = False  # Skip SSL verification for government websites with cert issues

    base_url = website_url.rstrip("/")
    all_urls: dict[str, str] = {}  # URL -> URL (for dedup)
    pages_tried = 0

    for path in _COMMON_PATHS:
        if pages_tried >= max_pages:
            break

        url = f"{base_url}{path}"
        pages_tried += 1

        try:
            logger.debug("Crawling %s for YouTube links", url)
            resp = sess.get(url, timeout=_TIMEOUT_S, allow_redirects=True)

            if resp.status_code != 200:
                continue

            final_host = (urlparse(resp.url).netloc or "").lower()
            # CivicPlus ``/youtube`` often 302s to youtube.com/{slug} — use that channel only,
            # not every footer link on YouTube's global chrome.
            if "youtube.com" in final_host:
                channel = _normalize_youtube_url(resp.url)
                if channel:
                    all_urls[channel] = channel
                    logger.debug("  → redirect to channel %s", channel)
                continue

            if resp.text:
                found = _extract_youtube_urls_from_html(resp.text)
                for yt_url in found:
                    all_urls[yt_url] = yt_url
                if found:
                    logger.debug("  → found %d YouTube URLs", len(found))

        except requests.RequestException as exc:
            logger.debug("Failed to crawl %s: %s", url, exc)

    return list(all_urls.values())


def search_multiple_queries(
    website_url: str,
    queries: Sequence[str] = None,
    *,
    session: requests.Session | None = None,
) -> list[str]:
    """
    Search for YouTube channels on jurisdiction website.

    Crawls the site's own pages only. No search engine is requested (#3689).

    Returns deduplicated list of YouTube URLs.
    """
    sess = session or requests.Session()
    sess.verify = False

    all_urls: dict[str, str] = {}

    for url in crawl_website_for_youtube(website_url, session=sess):
        all_urls[url] = url

    return list(all_urls.values())


