"""Check each pasted website politely (#2766): reachable, not shared, not a directory, names the place."""

from __future__ import annotations

import html
import re
import time
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx
from core_lib.http import honest_user_agent
from loguru import logger

from ingestion.website_lookup.batches import fix_mojibake

# Statewide portals: the portal itself is not a local government's site, but its subdomains can be
# (lares.pr.gov is the Lares municipio's own site), so these match the exact host only.
PORTAL_HOSTS = ("pr.gov", "usa.gov")
# Directories and platforms: the host and every subdomain are refused.
DENY_HOSTS = (
    "okcounties.org",
    "wikipedia.org",
    "facebook.com",
    "ballotpedia.org",
    "city-data.com",
    "yelp.com",
    "tripadvisor.com",
    "linkedin.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "youtube.com",
    "mapquest.com",
    "zillow.com",
    "nacocounties.org",
    "census.gov",
)
# A bot check or challenge page is not the site: it is never verified, and we don't try to get past it
# (AGENTS.md). The answer stays "blocked" for the owner to look at.
BOT_CHECK_MARKERS = (
    "one moment, please",
    "just a moment",
    "attention required",
    "checking your browser",
    "challenge-platform",
    "cf-chl",
    "sgcaptcha",
    "wordfence",
    "captcha",
)
NAME_SUFFIXES = (" town", " township", " municipio", " county", " city")
MIN_INTERVAL = 1.0
TIMEOUT = 15.0
MAX_BYTES = 200_000


@dataclass
class CheckResult:
    status: str
    detail: str = ""
    http_status: int | None = None
    final_url: str | None = None
    page_title: str | None = None
    page_excerpt: str | None = None


TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
DROP_BLOCKS_RE = re.compile(
    r"<(script|style|nav|noscript|svg|header|footer|head|template|select)\b[^>]*>.*?</\1\s*>|<!--.*?-->",
    re.IGNORECASE | re.DOTALL,
)
TAG_RE = re.compile(r"<[^>]+>")
TITLE_MAX = 200
EXCERPT_MAX = 600


def extract_title(page: str) -> str | None:
    m = TITLE_RE.search(page or "")
    if not m:
        return None
    t = " ".join(html.unescape(TAG_RE.sub(" ", m.group(1))).split())
    return t[:TITLE_MAX] or None


def _visible_text(fragment: str) -> str:
    body = DROP_BLOCKS_RE.sub(" ", fragment)
    # A script or style cut off by the size cap has no closing tag: drop it to the end.
    body = re.sub(r"<(script|style)\b.*", " ", body, flags=re.IGNORECASE | re.DOTALL)
    body = re.sub(r"<title[^>]*>.*?</title>", " ", body, flags=re.IGNORECASE | re.DOTALL)
    # Unescape, then strip tags again: some builders put escaped markup (&lt;div ...&gt;) in the page.
    return " ".join(TAG_RE.sub(" ", html.unescape(TAG_RE.sub(" ", body))).split())


def extract_excerpt(page: str) -> str | None:
    """Crude visible text, from <body> and from the whole page; keep whichever has less CSS/JS noise."""
    page = page or ""
    start = re.search(r"<body\b", page, flags=re.IGNORECASE)
    candidates = [_visible_text(page)]
    if start:
        candidates.append(_visible_text(page[start.start():]))
    candidates = [c[:EXCERPT_MAX] for c in candidates if c]
    if not candidates:
        return None
    return min(candidates, key=lambda c: (c.count("{") + c.count("}") + c.count(";")) / max(len(c), 1))


def host_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host.removeprefix("www.")


def is_denied(host: str) -> bool:
    return host in PORTAL_HOSTS or any(host == d or host.endswith("." + d) for d in DENY_HOSTS)


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).casefold()


def core_name(name: str) -> str:
    n = fold(fix_mojibake(name)).strip()
    for suf in NAME_SUFFIXES:
        if n.endswith(suf):
            n = n[: -len(suf)].strip()
    return n


def name_in_text(name: str, text: str) -> bool:
    core = core_name(name)
    return bool(core) and core in fold(html.unescape(text))


def is_bot_check(text: str) -> bool:
    head = (text or "")[:20_000].casefold()
    return any(m in head for m in BOT_CHECK_MARKERS)


def shared_hosts(latest: dict[str, str]) -> set[str]:
    """Hosts that more than one jurisdiction got, from {jurisdiction_id: website_url} of latest answers."""
    seen: dict[str, set[str]] = {}
    for jid, url in latest.items():
        if url:
            seen.setdefault(host_of(url), set()).add(jid)
    return {h for h, ids in seen.items() if len(ids) > 1}


def precheck(url: str | None, host_counts_shared: set[str]) -> CheckResult | None:
    """The network-free rules; None means go on to fetch."""
    if not url:
        return CheckResult("blank")
    host = host_of(url)
    if host in host_counts_shared:
        return CheckResult("rejected:shared_host", host)
    if is_denied(host):
        return CheckResult("rejected:directory", host)
    return None


class Checker:
    """Fetches one URL at a time, at least MIN_INTERVAL seconds apart."""

    def __init__(self) -> None:
        self._last = 0.0
        self._client = httpx.Client(
            headers={"User-Agent": honest_user_agent()},
            follow_redirects=True,
            timeout=TIMEOUT,
        )

    def close(self) -> None:
        self._client.close()

    def check(self, url: str | None, name: str, shared: set[str]) -> CheckResult:
        pre = precheck(url, shared)
        if pre:
            return pre
        wait = MIN_INTERVAL - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        try:
            with self._client.stream("GET", url) as r:
                self._last = time.monotonic()
                final = str(r.url)
                if r.status_code >= 400:
                    return CheckResult(
                        f"rejected:http_{r.status_code}", "", r.status_code, final
                    )
                buf = b""
                for chunk in r.iter_bytes():
                    buf += chunk
                    if len(buf) >= MAX_BYTES:
                        break
                text = buf[:MAX_BYTES].decode(r.encoding or "utf-8", errors="replace")
                if is_bot_check(text):
                    return CheckResult("blocked:bot_check", "", r.status_code, final)
                title, excerpt = extract_title(text), extract_excerpt(text)
                if name_in_text(name, text):
                    return CheckResult(
                        "verified", "", r.status_code, final, title, excerpt
                    )
                return CheckResult(
                    "rejected:name_missing",
                    core_name(name),
                    r.status_code,
                    final,
                    title,
                    excerpt,
                )
        except httpx.HTTPError as exc:
            self._last = time.monotonic()
            logger.warning("unreachable {}: {}", url, type(exc).__name__)
            return CheckResult("unreachable", type(exc).__name__)
