"""Local news from the Internet Archive's "Local News – U.S." collection, read through the Wayback Machine (#4896).

    python -m ingestion.internet_archive.local_news sites [--dry-run]
    python -m ingestion.internet_archive.local_news wayback --out DIR [--since-days 28] [--limit N] [--start-at I]
    python -m ingestion.internet_archive.local_news load DIR [--dry-run]

archive.org crawls a seed list of US local news sites every day (collection ``local-news-us``). The crawl
items themselves are access-restricted, so their WARC and CDX files cannot be downloaded; the captures are
read through the Wayback Machine's public CDX API instead.

* ``sites`` loads the seed list into ``bronze.bronze_ia_local_news_site`` (one row per seed URL).
* ``wayback`` needs no database: it reads the seed list from archive.org and, for each site, asks the
  Wayback CDX API for the days its homepage was captured (an exact-URL lookup, which is fast; a whole-site
  lookup scans every capture the site ever had and took about 47 s a site). It reads up to ``HOME_READS``
  saved homepages spread across the window and keeps the site's own story links with their link text, the
  headline as the site printed it. A story already on the last homepage saved before the window is dropped
  unless its URL dates it inside the window. The newest homepage also gives the place the site declares
  (title, og:site_name, meta description, JSON-LD addressLocality / addressRegion). It writes ``sites.jsonl``
  and ``articles.jsonl`` to ``--out``. It runs in a GitHub Actions job because the VPN here blocks
  web.archive.org.
* ``load`` lands those files: homepage signals in ``bronze.bronze_ia_local_news_site_home``, articles in
  ``bronze.bronze_news_item`` with ``source = 'ia_local_news'``. Upsert only.

Politeness (AGENTS.md, "Scraping"): every request names ``open-navigator``, one at a time, at least
``DELAY`` seconds apart (24 a minute: the Wayback Machine's CDX API refuses an IP above roughly that, #4943). A 429
with a Retry-After of at most ``MAX_WAIT`` is waited out once; a second 429, an untimed one, or a 403 stops the run
(exit 3) with everything gathered so far written. ``CONNECT_FAILS`` refused or timed-out connections in a row are the
Wayback Machine throttling us: the reader waits ``COOLDOWN`` seconds once, and the next such run stops it (exit 3). Only a story's headline
(its link text on the site's own homepage), its date and its link are kept: no article text.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
from loguru import logger
from scrapers.net.direct import get_with_direct_fallback
from scrapers.net.public_dns import public_dns_transport

SOURCE = "ia_local_news"
SEED_LIST = "local-news-us-seedlist-2025-07-17.txt"
SEED_URL = f"https://archive.org/download/local-news-us/{SEED_LIST}"
CDX_URL = "https://web.archive.org/cdx/search/cdx"
REPLAY_URL = "https://web.archive.org/web/{stamp}id_/{url}"
WAYBACK_LINK = "https://web.archive.org/web/{stamp}/{url}"
USER_AGENT = "open-navigator/1.0 (civic research; https://github.com/getcommunityone/open-navigator)"
DELAY = 2.5
MAX_WAIT = 300.0
PRIOR_DAYS = 10
HOME_READS = 3
HOME_BYTES = 400_000
MAX_FAILURES_IN_A_ROW = 25
CONNECT_FAILS = 3
FORBIDDEN_FAILS = 3
COOLDOWN = 600.0

SITE_TABLE = "bronze.bronze_ia_local_news_site"
HOME_TABLE = "bronze.bronze_ia_local_news_site_home"
ITEM_TABLE = "bronze.bronze_news_item"

# Hosts that carry many local sites under one domain: the site is the host plus its first path segments.
MULTI_SITE_HOSTS = {"patch.com": 2, "wixsite.com": 1}

_SKIP_SEGMENTS = {
    "tag",
    "tags",
    "category",
    "categories",
    "author",
    "authors",
    "topic",
    "topics",
    "search",
    "page",
    "feed",
    "rss",
    "wp-json",
    "wp-content",
    "wp-admin",
    "login",
    "account",
    "subscribe",
    "newsletter",
    "newsletters",
    "obituaries",
    "obituary",
    "obits",
    "classifieds",
    "contact",
    "about",
    "privacy",
    "terms",
    "advertise",
    "events",
    "calendar",
    "photos",
    "gallery",
    "galleries",
    "video",
    "videos",
    "weather",
    "puzzles",
    "games",
    "comics",
    "horoscopes",
    "cdn-cgi",
    "amp-stories",
    "staff",
}
_DATE_IN_PATH = re.compile(
    r"/((?:19|20)\d\d)[/-](0[1-9]|1[0-2])[/-](0[1-9]|[12]\d|3[01])(?=[/-]|$)"
)
_ID_TOKEN = re.compile(r"^(?:\d{4,}|[0-9a-f]{8,}|[a-z]*\d+[a-z\d]*\d)$")
_EXT = re.compile(r"\.(?:html?|php|aspx?|shtml|cfm)$", re.IGNORECASE)


class Blocked(RuntimeError):
    """The Wayback Machine refused us (403, or 429 twice): stop the run."""


@dataclass(frozen=True)
class Seed:
    site_url: str
    host: str
    path: str
    site_key: str


@dataclass
class Article:
    site_key: str
    url: str
    title: str
    published_on: str | None
    capture_at: str
    wayback_url: str
    author: str | None = None


@dataclass
class SiteHome:
    site_key: str
    capture_url: str | None
    capture_at: str | None
    http_status: int | None
    title: str | None
    site_name: str | None
    description: str | None
    locality: str | None
    region: str | None
    articles: int
    error: str | None = None
    read_at: str | None = None  # when we asked the Wayback Machine (#5673)


# ---------------------------------------------------------------- seeds


def _bare_host(netloc: str) -> str:
    host = netloc.lower().split("@")[-1].split(":")[0]
    return host.removeprefix("www.")


def site_key_for(host: str, path: str) -> str:
    """The outlet key: the host, or host plus its first path segments on a multi-site host (Patch, Wix)."""
    for base, depth in MULTI_SITE_HOSTS.items():
        if host == base or host.endswith("." + base):
            parts = [p for p in path.split("/") if p][:depth]
            if len(parts) == depth:
                return host + "/" + "/".join(p.lower() for p in parts)
    return host


# Proprietary competitors excluded from local news links/fetches (owner, 2026-12-20, #4962).
# openpublica.com is explicitly allowed. Keep in sync with web_docs/docs/data-sources/citations.md.
EXCLUDED_COMPETITOR_HOSTS = (
    "patch.com",
    "americansentiment.com",
    "prophecygov.com",
    "groundvue.org",
    "uslege.ai",
    "myhamlet.com",
    "govwell.com",
    "citizenportal.ai",
    "mytownview.com",
    "aware-lens.com",
    "fiscalnote.com",
    "civictally.com",
)


def is_excluded_host(host_or_key: str) -> bool:
    """True when a host or site_key belongs to an excluded competitor (never openpublica.com)."""
    host = _bare_host(host_or_key.split("/", 1)[0])
    if host == "openpublica.com" or host.endswith(".openpublica.com"):
        return False
    return any(host == h or host.endswith("." + h) for h in EXCLUDED_COMPETITOR_HOSTS)


def parse_seed_list(text: str) -> list[Seed]:
    """One Seed per distinct non-competitor site key, in list order. Bare hosts get http://; fragments and queries go."""
    seen: set[str] = set()
    out: list[Seed] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "://" not in line:
            line = "http://" + line
        parts = urlsplit(line)
        host = _bare_host(parts.netloc)
        if not host or "." not in host or is_excluded_host(host):
            continue
        path = parts.path or "/"
        key = site_key_for(host, path)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            Seed(
                site_url=f"{parts.scheme}://{parts.netloc}{path}",
                host=host,
                path=path,
                site_key=key,
            )
        )
    return out


# ---------------------------------------------------------------- articles


def is_article_url(url: str) -> bool:
    """A story page (its query string ignored): not a section/tag/author/obituary page, and a slug of at least
    four words, a date in the path, or a numeric id under a story/article/news segment."""
    parts = urlsplit(url)
    segs = [s for s in parts.path.lower().split("/") if s]
    if not segs or any(s in _SKIP_SEGMENTS for s in segs):
        return False
    if re.search(
        r"\.(?:jpe?g|png|gif|svg|pdf|xml|json|css|js|mp[34]|ico|txt)$", segs[-1]
    ):
        return False
    if len(_slug_words(segs)) >= 4:
        return True
    if _DATE_IN_PATH.search(parts.path) and len(segs) >= 4:
        return True
    return bool(re.fullmatch(r"\d{5,}", _EXT.sub("", segs[-1]))) and any(
        s in {"story", "stories", "article", "articles", "news"} for s in segs[:-1]
    )


def _slug_words(segs: list[str]) -> list[str]:
    """The words of the longest hyphenated segment, with id tokens dropped."""
    best: list[str] = []
    for seg in segs:
        seg = _EXT.sub("", seg)
        if "-" not in seg and "_" not in seg:
            continue
        words = [w for w in re.split(r"[-_]+", seg) if w and not _ID_TOKEN.match(w)]
        if len(words) > len(best):
            best = words
    return best


def date_in_url(url: str) -> date | None:
    m = _DATE_IN_PATH.search(urlsplit(url).path)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def canonical_url(url: str) -> str:
    """Scheme https, host without www., the path as captured, no query or fragment, no trailing slash."""
    parts = urlsplit(url)
    path = parts.path.rstrip("/") or "/"
    return f"https://{_bare_host(parts.netloc)}{path}"


def _stamp_iso(stamp: str) -> str:
    s = (stamp + "00000000000000")[:14]
    return datetime.strptime(s, "%Y%m%d%H%M%S").replace(tzinfo=UTC).isoformat()


# ---------------------------------------------------------------- homepage signals

_META = re.compile(r"<meta\b[^>]*>", re.IGNORECASE | re.DOTALL)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_JSONLD = re.compile(
    r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL
)


def _clean(text: str | None, limit: int = 400) -> str | None:
    if not text:
        return None
    t = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text))).strip()
    return t[:limit] or None


def _find_address(node: Any) -> tuple[str | None, str | None]:
    if isinstance(node, dict):
        addr = node.get("address")
        if isinstance(addr, list) and addr:
            addr = addr[0]
        if isinstance(addr, dict):
            loc, reg = addr.get("addressLocality"), addr.get("addressRegion")
            if isinstance(loc, str) and loc.strip():
                return loc.strip(), reg.strip() if isinstance(reg, str) else None
        for value in node.values():
            found = _find_address(value)
            if found[0]:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _find_address(value)
            if found[0]:
                return found
    return None, None


def parse_home(page: str) -> dict[str, str | None]:
    """Title, og:site_name, meta description and the first JSON-LD address the homepage declares."""
    metas: dict[str, str] = {}
    for tag in _META.findall(page):
        attrs = {k.lower(): (a if a else b) for k, a, b in _ATTR.findall(tag)}
        name = (attrs.get("property") or attrs.get("name") or "").lower()
        if name and "content" in attrs and name not in metas:
            metas[name] = attrs["content"]
    title = _TITLE.search(page)
    locality = region = None
    for block in _JSONLD.findall(page):
        try:
            data = json.loads(block.strip())
        except (ValueError, TypeError):
            continue
        locality, region = _find_address(data)
        if locality:
            break
    return {
        "title": _clean(title.group(1) if title else None, 300),
        "site_name": _clean(metas.get("og:site_name"), 200),
        "description": _clean(metas.get("og:description") or metas.get("description")),
        "locality": _clean(locality, 120),
        "region": _clean(region, 60),
    }


# ---------------------------------------------------------------- Wayback client


class Wayback:
    """One request at a time, ``delay`` seconds apart; skips an isolated per-site 403 (e.g. robots-excluded domains)
    and stops on ``FORBIDDEN_FAILS`` 403s in a row, a second 429, or a second run of refused connections."""

    def __init__(
        self,
        client: httpx.Client,
        delay: float = DELAY,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.client = client
        self.delay = delay
        self.sleep = sleep
        self._last = 0.0
        self._waited_429 = False
        self._connect_fails = 0
        self._forbidden_fails = 0
        self._cooled = False

    def get(
        self,
        url: str,
        params: dict[str, Any] | list[tuple[str, Any]] | None = None,
        retried: bool = False,
    ) -> httpx.Response:
        gap = self.delay - (time.monotonic() - self._last)
        if gap > 0:
            self.sleep(gap)
        self._last = time.monotonic()
        try:
            # Over the VPN, a failed connection gets one try on the home line. With no VPN this is a plain get.
            resp = get_with_direct_fallback(self.client, url, params=params)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            self._refused(url, exc)
            raise
        self._connect_fails = 0
        if resp.status_code == 403:
            self._forbidden_fails += 1
            if self._forbidden_fails >= FORBIDDEN_FAILS:
                raise Blocked(f"{self._forbidden_fails} 403s in a row (last: {url})")
            logger.warning(
                "403 from {} ({} of {} in a row; skipping this site)",
                url,
                self._forbidden_fails,
                FORBIDDEN_FAILS,
            )
            return resp
        self._forbidden_fails = 0
        if resp.status_code >= 500 and not retried:
            self.sleep(5)
            return self.get(url, params, retried=True)
        if resp.status_code == 429:
            wait = retry_after(resp.headers.get("Retry-After"))
            if self._waited_429 or wait is None or wait > MAX_WAIT:
                raise Blocked(
                    f"429 from {url} (Retry-After {resp.headers.get('Retry-After')!r})"
                )
            self._waited_429 = True
            logger.warning("429 from the Wayback Machine: waiting {:.0f} s once", wait)
            self.sleep(wait)
            self._last = time.monotonic()
            return self.get(url, params)
        return resp

    def _refused(self, url: str, exc: Exception) -> None:
        """Count a refused connection; wait once after ``CONNECT_FAILS`` in a row, stop on the next run."""
        self._connect_fails += 1
        if self._connect_fails < CONNECT_FAILS:
            return
        if self._cooled:
            raise Blocked(
                f"{self._connect_fails} refused connections in a row again ({url}: {type(exc).__name__})"
            )
        self._cooled = True
        self._connect_fails = 0
        logger.warning(
            "{} refused connections in a row: the Wayback Machine is throttling us; waiting {:.0f} s once",
            CONNECT_FAILS,
            COOLDOWN,
        )
        self.sleep(COOLDOWN)
        self._last = time.monotonic()

    def homepage_stamps(self, seed: Seed, start: date) -> list[str]:
        """One capture a day of the site's homepage since ``start``, oldest first (an exact-URL lookup: fast)."""
        params: list[tuple[str, Any]] = [
            ("url", seed.site_url),
            ("from", start.strftime("%Y%m%d")),
            ("filter", "statuscode:200"),
            ("collapse", "timestamp:8"),
            ("fl", "timestamp"),
        ]
        resp = self.get(CDX_URL, params)
        resp.raise_for_status()
        return [ln.strip() for ln in resp.text.splitlines() if ln.strip().isdigit()]

    def page(self, stamp: str, url: str) -> httpx.Response:
        """The page as captured (``id_``: the original HTML, links not rewritten)."""
        return self.get(REPLAY_URL.format(stamp=stamp, url=url))


def retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None


def _stamp_from_replay(url: str) -> str | None:
    m = re.search(r"/web/(\d{8,14})", url)
    return _stamp_iso(m.group(1)) if m else None


def pick_stamps(
    stamps: list[str], since: date, reads: int = HOME_READS
) -> tuple[str | None, list[str]]:
    """The last capture before ``since`` (to drop stories already up), and up to ``reads`` captures in the
    window, newest first, spread about evenly across it."""
    cut = since.strftime("%Y%m%d")
    before = [s for s in stamps if s[:8] < cut]
    inside = sorted((s for s in stamps if s[:8] >= cut), reverse=True)
    if len(inside) <= reads:
        chosen = inside
    else:
        step = (len(inside) - 1) / (reads - 1)
        chosen = [inside[round(i * step)] for i in range(reads)]
    return (before[-1] if before else None), chosen


_LINK = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.IGNORECASE | re.DOTALL)
_HREF = re.compile(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.IGNORECASE)
_NAV_TEXT = re.compile(
    r"^(read more|continue reading|more|click here|full story|watch|listen)\b",
    re.IGNORECASE,
)


_DATA_URL = re.compile(
    r'"(?:url|permalink|canonical_url|link|href|website_url)"\s*:\s*"((?:[^"\\]|\\.){8,400})"'
)
_DATA_HEADLINE = re.compile(
    r'"(?:headline|headlines"\s*:\s*\{\s*"basic)"\s*:\s*"((?:[^"\\]|\\.){10,400})"'
)
_DATA_AUTHORS_BLOCK = re.compile(r'"authors"\s*:\s*\[([^\]]{0,2000})\]')
_DATA_AUTHOR_OBJ = re.compile(r'"author"\s*:\s*\{([^}]{0,800})\}')
_DATA_AUTHOR_NAME = re.compile(r'"name"\s*:\s*"((?:[^"\\]|\\.){2,120})"')
_DATA_AUTHOR_STR = re.compile(r'"author"\s*:\s*"((?:[^"\\]|\\.){2,120})"')
PAIR_CHARS = 2500


def _clean_author(raw: str) -> str | None:
    text = _clean(_json_text(raw), 120)
    if not text:
        return None
    text = re.sub(r"^by\s+", "", text, flags=re.IGNORECASE).strip()
    if not text or len(text) < 2 or len(text) > 100 or "http" in text.lower():
        return None
    return text


def _author_entries(page: str) -> list[tuple[int, str]]:
    """(char offset, byline) pairs found in embedded page JSON (public journalist bylines)."""
    entries: list[tuple[int, str]] = []
    for m in _DATA_AUTHORS_BLOCK.finditer(page):
        names: list[str] = []
        for nm in _DATA_AUTHOR_NAME.finditer(m.group(1)):
            cleaned = _clean_author(nm.group(1))
            if cleaned and cleaned not in names:
                names.append(cleaned)
        if names:
            entries.append((m.start(), ", ".join(names[:3])))
    for m in _DATA_AUTHOR_OBJ.finditer(page):
        nm = _DATA_AUTHOR_NAME.search(m.group(1))
        if nm:
            cleaned = _clean_author(nm.group(1))
            if cleaned:
                entries.append((m.start(), cleaned))
    for m in _DATA_AUTHOR_STR.finditer(page):
        cleaned = _clean_author(m.group(1))
        if cleaned:
            entries.append((m.start(), cleaned))
    entries.sort(key=lambda pair: pair[0])
    return entries


def authors_on_page(page: str, seed: Seed) -> dict[str, str]:
    """Story URL -> journalist byline from embedded page data, paired strictly within each
    story's own stretch between URLs (never guessing across stories)."""
    authors = _author_entries(page)
    urls = [
        (m.start(), _story_url(_json_text(m.group(1)), seed))
        for m in _DATA_URL.finditer(page)
    ]
    found = [(pos, u) for pos, u in urls if u]
    if not authors or not found:
        return {}
    before: dict[str, str] = {}
    after: dict[str, str] = {}
    for i, (pos, url) in enumerate(found):
        lo = found[i - 1][0] if i else pos - PAIR_CHARS
        hi = found[i + 1][0] if i + 1 < len(found) else pos + PAIR_CHARS
        prev = [a for p, a in authors if max(lo, pos - PAIR_CHARS) < p < pos]
        nxt = [a for p, a in authors if pos < p < min(hi, pos + PAIR_CHARS)]
        if prev:
            before.setdefault(url, prev[-1])
        if nxt:
            after.setdefault(url, nxt[0])
    chosen = before if len(before) >= len(after) else after
    return chosen


def _story_url(href: str, seed: Seed) -> str | None:
    """The canonical URL of a link to one of the site's own stories, else None."""
    href = href.strip()
    if not href or href.startswith(("#", "mailto:", "javascript:", "tel:")):
        return None
    absolute = urljoin(seed.site_url, unescape(href))
    parts = urlsplit(absolute)
    host = _bare_host(parts.netloc)
    if host != seed.host and not host.endswith("." + seed.host):
        return None
    scope = seed.site_key.split("/", 1)[1] if "/" in seed.site_key else None
    if scope and not parts.path.lower().lstrip("/").startswith(scope):
        return None
    if not is_article_url(absolute.split("#", 1)[0].split("?", 1)[0]):
        return None
    return canonical_url(absolute)


def _json_text(raw: str) -> str:
    try:
        return json.loads(f'"{raw}"')
    except ValueError:
        return raw.replace("\\/", "/")


def links_on_page(page: str, seed: Seed) -> dict[str, str]:
    """Stories on a captured homepage: the site's own article URLs and their headlines.

    From links, the link text. Pages built from embedded data (WordPress VIP, Arc XP) carry the story's URL
    and its ``headline`` (or ``headlines.basic``) in a script instead. A page writes its stories one way, headline
    before URL or after it; whichever way more stories fit decides, and each URL takes the headline in its own
    stretch between URLs, within ``PAIR_CHARS`` characters. A headline shorter than four words is skipped; link text wins over
    data, and the longest text for a URL is kept."""
    out: dict[str, str] = {}
    for attrs, inner in _LINK.findall(page):
        m = _HREF.search(attrs)
        url = _story_url((m.group(1) or m.group(2) or "") if m else "", seed)
        if not url:
            continue
        text = _clean(inner, 300)
        if not text or len(text.split()) < 4 or _NAV_TEXT.match(text):
            continue
        if len(text) > len(out.get(url, "")):
            out[url] = text
    heads = [
        (m.start(), _clean(_json_text(m.group(1)), 300))
        for m in _DATA_HEADLINE.finditer(page)
    ]
    heads = [(pos, h) for pos, h in heads if h and len(h.split()) >= 4]
    urls = [
        (m.start(), _story_url(_json_text(m.group(1)), seed))
        for m in _DATA_URL.finditer(page)
    ]
    found = [(pos, u) for pos, u in urls if u]
    if not heads or not found:
        return out
    before: dict[str, str] = {}
    after: dict[str, str] = {}
    for i, (pos, url) in enumerate(found):
        lo = found[i - 1][0] if i else pos - PAIR_CHARS
        hi = found[i + 1][0] if i + 1 < len(found) else pos + PAIR_CHARS
        prev = [h for p, h in heads if max(lo, pos - PAIR_CHARS) < p < pos]
        nxt = [h for p, h in heads if pos < p < min(hi, pos + PAIR_CHARS)]
        if prev:
            before.setdefault(url, prev[-1])
        if nxt:
            after.setdefault(url, nxt[0])
    # The page's own order decides: pair every story the way most of them are written.
    for url, head in (before if len(before) >= len(after) else after).items():
        out.setdefault(url, head)
    return out


def read_site(wb: Wayback, seed: Seed, since: date) -> tuple[SiteHome, list[Article]]:
    """The stories the site's homepage listed since ``since`` and what the homepage declares about the site.
    A story already on the last homepage before ``since`` is dropped unless its URL dates it inside the window.
    Network errors land in ``error``; a 403 or a second 429 raises ``Blocked``."""
    home = SiteHome(
        site_key=seed.site_key,
        capture_url=None,
        capture_at=None,
        http_status=None,
        title=None,
        site_name=None,
        description=None,
        locality=None,
        region=None,
        articles=0,
        read_at=datetime.now(UTC).isoformat(),
    )
    found: dict[
        str, tuple[str, str, str | None]
    ] = {}  # url -> (first stamp, headline, author)
    old: set[str] = set()
    try:
        stamps = wb.homepage_stamps(seed, since - timedelta(days=PRIOR_DAYS))
        before, chosen = pick_stamps(stamps, since)
        if not chosen:
            home.error = "no homepage capture in the window"
            return home, []
        for n, stamp in enumerate(chosen):
            resp = wb.page(stamp, seed.site_url)
            if n == 0:
                home.http_status = resp.status_code
                home.capture_url = str(resp.url)
                home.capture_at = _stamp_from_replay(str(resp.url)) or _stamp_iso(stamp)
            if resp.status_code != 200:
                continue
            text = resp.text[:HOME_BYTES]
            if n == 0:
                for k, v in parse_home(text).items():
                    setattr(home, k, v)
            page_authors = authors_on_page(text, seed)
            for url, headline in links_on_page(text, seed).items():
                prev = found.get(url)
                author = page_authors.get(url)
                if prev is None or stamp < prev[0]:
                    found[url] = (
                        stamp,
                        headline
                        if prev is None or len(headline) >= len(prev[1])
                        else prev[1],
                        author or (prev[2] if prev else None),
                    )
                elif not prev[2] and author:
                    found[url] = (prev[0], prev[1], author)
        if before and found:
            resp = wb.page(before, seed.site_url)
            if resp.status_code == 200:
                old = set(links_on_page(resp.text[:HOME_BYTES], seed))
    except Blocked:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        home.error = f"{type(exc).__name__}: {exc}"[:300]
    articles: list[Article] = []
    for url, (stamp, headline, author) in found.items():
        day = date_in_url(url)
        if day is not None and day < since:
            continue
        if day is None and url in old:
            continue
        articles.append(
            Article(
                site_key=seed.site_key,
                url=url,
                title=headline,
                published_on=day.isoformat() if day else None,
                capture_at=_stamp_iso(stamp),
                wayback_url=WAYBACK_LINK.format(stamp=stamp, url=seed.site_url),
                author=author,
            )
        )
    articles.sort(key=lambda a: a.capture_at, reverse=True)
    home.articles = len(articles)
    return home, articles


def run_wayback(seeds: list[Seed], out: Path, since: date, wb: Wayback) -> int:
    """Read every seed, appending to ``out``/sites.jsonl and articles.jsonl. Exit code 3 when blocked."""
    out.mkdir(parents=True, exist_ok=True)
    failures = 0
    with (
        (out / "sites.jsonl").open("a") as fs,
        (out / "articles.jsonl").open("a") as fa,
    ):
        for i, seed in enumerate(seeds, 1):
            started = time.monotonic()
            try:
                home, articles = read_site(wb, seed, since)
                logger.info(
                    "{}/{} {}: {} stories in {:.0f} s{}",
                    i,
                    len(seeds),
                    seed.site_key,
                    len(articles),
                    time.monotonic() - started,
                    f" ({home.error})" if home.error else "",
                )
            except Blocked as exc:
                logger.error(
                    "Stopped at site {} of {} ({}): {}",
                    i,
                    len(seeds),
                    seed.site_key,
                    exc,
                )
                return 3
            fs.write(json.dumps(asdict(home)) + "\n")
            for a in articles:
                fa.write(json.dumps(asdict(a)) + "\n")
            failures = failures + 1 if home.error else 0
            if failures >= MAX_FAILURES_IN_A_ROW:
                logger.error(
                    "{} sites in a row failed: stopping at {} of {}",
                    failures,
                    i,
                    len(seeds),
                )
                return 4
            if i % 50 == 0:
                fs.flush()
                fa.flush()
                logger.info("{} of {} sites read", i, len(seeds))
    logger.success("Read {} sites into {}", len(seeds), out)
    return 0


# ---------------------------------------------------------------- warehouse

DDL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {SITE_TABLE} (
        site_key   text        PRIMARY KEY,
        site_url   text        NOT NULL,
        host       text        NOT NULL,
        path       text        NOT NULL,
        seed_list  text        NOT NULL,
        fetched_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE IF NOT EXISTS {HOME_TABLE} (
        site_key    text        PRIMARY KEY,
        capture_url text,
        capture_at  timestamptz,
        http_status int,
        title       text,
        site_name   text,
        description text,
        locality    text,
        region      text,
        articles    int,
        error       text,
        fetched_at  timestamptz NOT NULL DEFAULT now()
    );
"""

UPSERT_SITE = f"""
    INSERT INTO {SITE_TABLE} (site_key, site_url, host, path, seed_list) VALUES %s
    ON CONFLICT (site_key) DO UPDATE SET site_url = EXCLUDED.site_url, seed_list = EXCLUDED.seed_list,
        fetched_at = now()
"""

UPSERT_HOME = f"""
    INSERT INTO {HOME_TABLE} (site_key, capture_url, capture_at, http_status, title, site_name, description,
        locality, region, articles, error, fetched_at) VALUES %s
    ON CONFLICT (site_key) DO UPDATE SET
        capture_url = COALESCE(EXCLUDED.capture_url, {HOME_TABLE}.capture_url),
        capture_at  = COALESCE(EXCLUDED.capture_at, {HOME_TABLE}.capture_at),
        http_status = EXCLUDED.http_status,
        title       = COALESCE(EXCLUDED.title, {HOME_TABLE}.title),
        site_name   = COALESCE(EXCLUDED.site_name, {HOME_TABLE}.site_name),
        description = COALESCE(EXCLUDED.description, {HOME_TABLE}.description),
        locality    = COALESCE(EXCLUDED.locality, {HOME_TABLE}.locality),
        region      = COALESCE(EXCLUDED.region, {HOME_TABLE}.region),
        articles    = EXCLUDED.articles,
        error       = EXCLUDED.error,
        -- the last read that answered (#5673): a failed read, or an older run loaded again, moves nothing
        fetched_at  = CASE WHEN EXCLUDED.error IS NULL THEN GREATEST({HOME_TABLE}.fetched_at, EXCLUDED.fetched_at)
                           ELSE {HOME_TABLE}.fetched_at END
"""
#: One UPSERT_HOME row. A run made before ``read_at`` was written counts from when it is loaded.
HOME_ROW = "(" + "%s, " * 11 + "COALESCE(%s::timestamptz, now()))"

UPSERT_ITEM = f"""
    INSERT INTO {ITEM_TABLE} (news_item_id, source, media_type, outlet_key, url, title, publisher, published_at,
        language, raw, first_seen_at) VALUES %s
    ON CONFLICT (news_item_id) DO UPDATE SET
        last_seen_at  = now(),
        title         = COALESCE(EXCLUDED.title, {ITEM_TABLE}.title),
        published_at  = COALESCE({ITEM_TABLE}.published_at, EXCLUDED.published_at),
        first_seen_at = LEAST({ITEM_TABLE}.first_seen_at, EXCLUDED.first_seen_at),
        raw           = EXCLUDED.raw
"""


def item_row(a: dict[str, Any]) -> tuple[Any, ...]:
    from psycopg2.extras import Json

    from ingestion.news.store import news_item_id

    published = f"{a['published_on']}T00:00:00+00:00" if a.get("published_on") else None
    raw = {
        "wayback_url": a["wayback_url"],
        "capture_at": a["capture_at"],
        "site_key": a["site_key"],
        "title_from": "link_text",
    }
    if a.get("author"):
        raw["author"] = a["author"]
    return (
        news_item_id(SOURCE, a["url"]),
        SOURCE,
        "article",
        a["site_key"],
        a["url"],
        a["title"],
        None,
        published,
        "en",
        Json(raw),
        a["capture_at"],
    )


def _read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    if not path.exists():
        return
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def _batched(rows: Iterable[Any], size: int = 2000) -> Iterator[list[Any]]:
    batch: list[Any] = []
    for r in rows:
        batch.append(r)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def load_dir(conn: Any, folder: Path) -> tuple[int, int]:
    """Land every sites.jsonl / articles.jsonl under ``folder`` (artifact folders nest them)."""
    from psycopg2.extras import execute_values

    from ingestion.news.store import create_tables

    create_tables(conn)
    with conn.cursor() as cur:
        cur.execute(DDL)
    homes = items = 0
    for sites_file in sorted(folder.rglob("sites.jsonl")):
        rows = [
            (
                h["site_key"],
                h.get("capture_url"),
                h.get("capture_at"),
                h.get("http_status"),
                h.get("title"),
                h.get("site_name"),
                h.get("description"),
                h.get("locality"),
                h.get("region"),
                h.get("articles"),
                h.get("error"),
                h.get("read_at"),
            )
            for h in _read_jsonl(sites_file)
        ]
        with conn.cursor() as cur:
            for batch in _batched(rows):
                execute_values(cur, UPSERT_HOME, batch, template=HOME_ROW)
        homes += len(rows)
    for art_file in sorted(folder.rglob("articles.jsonl")):
        seen: dict[str, tuple[Any, ...]] = {}
        for a in _read_jsonl(art_file):
            row = item_row(a)
            seen[row[0]] = row
        with conn.cursor() as cur:
            for batch in _batched(seen.values()):
                execute_values(cur, UPSERT_ITEM, batch)
        items += len(seen)
    conn.commit()
    return homes, items


def select_sites(seeds: list[Seed], wanted: list[str]) -> list[Seed]:
    """Select requested site keys from ``seeds``, synthesizing a ``https://`` Seed for any
    non-competitor domain not in the archive.org seed list (#4976)."""
    by_key = {sd.site_key: sd for sd in seeds}
    out: list[Seed] = []
    for raw in wanted:
        key = raw.strip().lower().rstrip("/")
        if not key or is_excluded_host(key):
            continue
        if key in by_key:
            out.append(by_key[key])
            continue
        host = _bare_host(key.split("/", 1)[0])
        if "." not in host:
            continue
        path = "/" + key.split("/", 1)[1] if "/" in key else "/"
        out.append(
            Seed(
                site_url=f"https://{host}{path}",
                host=host,
                path=path,
                site_key=site_key_for(host, path),
            )
        )
    return out


def fetch_seeds(client: httpx.Client) -> list[Seed]:
    resp = client.get(SEED_URL, follow_redirects=True)
    resp.raise_for_status()
    return parse_seed_list(resp.text)


# ---------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m ingestion.internet_archive.local_news",
        description=__doc__.split("\n")[0],
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_sites = sub.add_parser("sites", help="load the archive.org seed list into bronze")
    p_sites.add_argument("--dry-run", action="store_true")
    p_wb = sub.add_parser(
        "wayback", help="read each site's captures from the Wayback Machine into JSONL"
    )
    p_wb.add_argument("--out", type=Path, required=True)
    p_wb.add_argument("--since-days", type=int, default=28)
    p_wb.add_argument(
        "--limit", type=int, default=0, help="read at most N sites (0 = all)"
    )
    p_wb.add_argument(
        "--start-at", type=int, default=0, help="skip the first N sites (resume)"
    )
    p_wb.add_argument(
        "--shard", default="", help="i/n: read every n-th site starting at i"
    )
    p_wb.add_argument("--delay", type=float, default=DELAY)
    p_wb.add_argument(
        "--sites", default="", help="comma-separated site keys: read only these"
    )
    p_load = sub.add_parser("load", help="land wayback JSONL files in bronze")
    p_load.add_argument("folder", type=Path)
    p_load.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    headers = {"User-Agent": USER_AGENT}
    if args.cmd == "sites":
        with httpx.Client(headers=headers, timeout=60) as client:
            seeds = fetch_seeds(client)
        logger.info(
            "{} sites in {} ({} Patch town pages)",
            len(seeds),
            SEED_LIST,
            sum(s.host == "patch.com" for s in seeds),
        )
        if args.dry_run:
            return 0
        from psycopg2.extras import execute_values

        from ingestion.news.store import connect

        conn = connect()
        with conn.cursor() as cur:
            cur.execute(DDL)
            execute_values(
                cur,
                UPSERT_SITE,
                [(s.site_key, s.site_url, s.host, s.path, SEED_LIST) for s in seeds],
            )
        conn.commit()
        logger.success("Loaded {} sites into {}", len(seeds), SITE_TABLE)
        return 0

    if args.cmd == "wayback":
        since = datetime.now(UTC).date() - timedelta(days=args.since_days)
        with httpx.Client(
            headers=headers,
            timeout=httpx.Timeout(60, connect=20),
            follow_redirects=True,
            transport=public_dns_transport(),
        ) as client:
            seeds = fetch_seeds(client)
            if args.shard:
                i, n = (int(x) for x in args.shard.split("/"))
                seeds = seeds[i::n]
            if args.sites:
                wanted = [k.strip() for k in args.sites.split(",") if k.strip()]
                seeds = select_sites(seeds, wanted)
            seeds = seeds[args.start_at :]
            if args.limit:
                seeds = seeds[: args.limit]
            logger.info(
                "Reading {} sites since {} from the Wayback Machine", len(seeds), since
            )
            return run_wayback(
                seeds, args.out, since, Wayback(client, delay=args.delay)
            )

    if args.dry_run:
        homes = sum(1 for f in args.folder.rglob("sites.jsonl") for _ in _read_jsonl(f))
        items = sum(
            1 for f in args.folder.rglob("articles.jsonl") for _ in _read_jsonl(f)
        )
        logger.info("Would load {} site homes and {} article rows", homes, items)
        return 0
    from ingestion.news.store import connect

    conn = connect()
    homes, items = load_dir(conn, args.folder)
    logger.success("Loaded {} site homes and {} articles", homes, items)
    return 0


if __name__ == "__main__":
    sys.exit(main())
