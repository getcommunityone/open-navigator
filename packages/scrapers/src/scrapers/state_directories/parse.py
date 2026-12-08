"""Link extraction and directory-link heuristics for state directory pages (#2538).

Pure functions, no network: shared by the crawler (which links to follow) and the
bronze loader (every outbound link and its anchor text).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup

SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "sms:", "data:", "ftp:")
SKIP_EXT = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".doc", ".docx",
    ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".mp3", ".mp4", ".mov", ".css", ".js", ".ico",
)  # fmt: skip

# Directory-ish: the URL or the anchor text suggests a list of local governments.
DIRECTORY_RE = re.compile(
    r"count(y|ies)|cit(y|ies)|town|municipal|local|government|directory|lookup|"
    r"parish|borough|village|township|find-|gov-?list|alpha|a-z|index",
    re.IGNORECASE,
)
LETTER_RE = re.compile(r"^[A-Za-z]$")
# Pages we never want to crawl into even when a keyword matches.
AVOID_RE = re.compile(
    r"login|signin|sign-in|logout|register|cart|search\?|/search/|calendar|"
    r"facebook|twitter|instagram|linkedin|youtube|privacy|accessibility|"
    r"/news|press-release|/jobs|careers|/events?/",
    re.IGNORECASE,
)

SOCIAL_HOSTS = (
    "facebook.com", "twitter.com", "x.com", "instagram.com", "youtube.com", "youtu.be",
    "linkedin.com", "tiktok.com", "pinterest.com", "nextdoor.com", "flickr.com",
    "google.com", "goo.gl", "bit.ly", "t.co", "apple.com", "play.google.com",
)  # fmt: skip


@dataclass(frozen=True)
class Link:
    url: str
    text: str


def clean_text(s: str) -> str:
    return " ".join((s or "").split())


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def bare_host(url_or_host: str) -> str:
    h = host_of(url_or_host) if "/" in url_or_host else url_or_host.lower()
    return h.removeprefix("www.")


def same_site(a: str, b: str) -> bool:
    """Same host, treating www and non-www as one site."""
    return bare_host(a) == bare_host(b)


def is_social(host: str) -> bool:
    h = host.removeprefix("www.")
    return any(h == s or h.endswith("." + s) for s in SOCIAL_HOSTS)


def extract_links(html: str, base_url: str) -> list[Link]:
    """Every http(s) ``<a href>`` as an absolute, fragment-free URL with cleaned anchor text.

    Duplicate (url, text) pairs collapse. Anchor text falls back to ``title``/``aria-label``
    or an image ``alt`` when the link has no visible text.
    """
    soup = BeautifulSoup(html, "lxml")
    base_tag = soup.find("base", href=True)
    base = urljoin(base_url, base_tag["href"]) if base_tag else base_url
    seen: set[tuple[str, str]] = set()
    out: list[Link] = []
    for a in soup.find_all("a", href=True):
        href = (a["href"] or "").strip()
        if not href or href.startswith("#") or href.lower().startswith(SKIP_SCHEMES):
            continue
        url, _ = urldefrag(urljoin(base, href))
        if urlsplit(url).scheme not in ("http", "https") or not host_of(url):
            continue
        text = clean_text(a.get_text(" "))
        if not text:
            img = a.find("img", alt=True)
            text = clean_text(
                a.get("title") or a.get("aria-label") or (img["alt"] if img else "")
            )
        key = (url, text)
        if key not in seen:
            seen.add(key)
            out.append(Link(url, text))
    return out


def looks_directory_like(link: Link) -> bool:
    """True if following this link is likely to lead to a list of counties/cities."""
    path = urlsplit(link.url).path.lower()
    if path.endswith(SKIP_EXT):
        return False
    hay = f"{link.url} {link.text}"
    if AVOID_RE.search(hay):
        return False
    if LETTER_RE.match(link.text):  # A-Z index pages
        return True
    return bool(DIRECTORY_RE.search(hay))
