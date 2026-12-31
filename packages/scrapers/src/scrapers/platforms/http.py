"""Polite HTTP for the meeting-platform readers (#536).

Every request the Granicus and Legistar readers make goes through :class:`PoliteClient`:

- **A descriptive User-Agent** naming the project, with no personal details.
- **robots.txt is honoured.** Each host's robots.txt is read once (RFC 9309: a 4xx
  means no rules, a 5xx means "assume everything is disallowed"). A disallowed URL
  raises :class:`RobotsDisallowed` before any request. A robots.txt that cannot be
  fetched at all (timeout, connection error) tells us nothing about the host's rules:
  it raises :class:`RobotsUnreachable` (status ``error``), never ``robots_disallowed``
  (#1503); nothing is fetched from that host.
  A public-meeting vendor that lets in only named search engines is the exception
  in ``AGENTS.md``: the government's archive is fetched as ``open-navigator`` when
  Googlebot, Slurp or msnbot may fetch that URL. A path those agents may not fetch
  stays disallowed. PrimeGov's robots.txt is ``Disallow: /`` for every agent and names no search engine, so only its
  public meeting lists and their documents (:data:`_PUBLIC_RECORD_PATHS`) are read past it (owner, #5748).
- **A per-host rate limit:** at least ``min_interval_s`` between requests to the same
  host (2 s for a PrimeGov portal), or the host's ``Crawl-delay`` when it asks for more.
- **Bot protection is respected, never worked around** (#443). A 403/429 or a
  challenge page raises :class:`Blocked`; nothing retries it with another identity.
  The host is then stopped for the rest of the run (#3562): every later :meth:`PoliteClient.get`
  to it raises :class:`Blocked` without sending a request.
- **One request at a time per host**, also when many portals are read at once
  (``scrapers.platforms.run --concurrency``, #3562). Subdomains of one shared vendor service
  (Vimeo, PrimeGov) count as one host (:func:`pace_key`).
- The only retries are over the home line, never with another identity. A connection
  failure gets the city-site direct-egress retry in
  :func:`scrapers.discovery.scrape_http.async_get_with_vpn_bypass`. A 403 or a bot-check
  page over the VPN gets one home-line retry per host (AGENTS.md, #2555, #3394): if that
  answers, the host is used direct from then on; if it is blocked too, the block stands.
  A 429 is never retried on another route, and YouTube hosts are never retried.

Tests pass their own ``httpx.AsyncClient`` (``httpx.MockTransport``) so nothing
touches the network.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any, Optional
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from loguru import logger

from scrapers.discovery.meeting_source_fingerprints import challenge_reason
from scrapers.discovery.scrape_http import (
    _direct_get,
    async_get_with_vpn_bypass,
    make_scrape_async_client,
    remember_direct_host,
)

# The robots.txt product token is the part before the slash.
ROBOT_NAME = "OpenNavigatorMeetingReader"
# #3236 / #3237: the name and the project, nothing more. Vendor firewalls refuse a longer one: Legistar's API answers 403
# to any User-Agent holding a web address ("+https://...", even "+github.com/..."), and IQM2 and Municode Meetings never
# answer one with a "(public meeting index for civic research)" comment. All 65 Legistar, 63 IQM2 and 23 Municode
# portals failed the 11 Dec 2026 crawl that way, on the VPN and the home line alike. This one is let in by all three
# and by Granicus, CivicClerk and Swagit; it still says who we are (AGENTS.md: identify as open-navigator),
# and ROBOT_NAME stays the robots.txt product token.
USER_AGENT = f"{ROBOT_NAME}/1.0 (open-navigator)"
DEFAULT_MIN_INTERVAL_S = 1.0

# Named search engines these vendors let in. A government's public meeting archive
# on the hosts below is read as open-navigator when one of these agents may fetch
# the URL (AGENTS.md). We never send their user agent.
_SEARCH_ENGINES = ("Googlebot", "Slurp", "msnbot")
_PUBLIC_MEETING_HOSTS = (
    "granicus.com",
    "legistar.com",
    "civicclerk.com",
    "swagit.com",
    "iqm2.com",
    "escribemeetings.com",
    "primegov.com",
    "civicweb.net",
    "novusagenda.com",
    "cablecast.tv",
    "suiteonemedia.com",
    "boarddocs.com",
    "municode.com",
    "municodemeetings.com",  # #4433: <place>-<st>.municodemeetings.com, a government's own meeting portal
    "townhallstreams.com",
    "vimeo.com",
)
# #5748: PrimeGov's robots.txt disallows every agent, search engines included, so the rule above never matches. The owner
# allowed the public meeting lists and the documents they link on 2026-12-30 (AGENTS.md, "PrimeGov meetings"). Nothing
# else on the portal; a Crawl-delay, 403, 429 or bot check still applies.
_PUBLIC_RECORD_PATHS = {
    "primegov.com": ("/api/v2/PublicPortal/List", "/Public/CompiledDocument", "/Portal/Meeting?"),
}
# A slower floor than ``min_interval_s`` for a vendor, whatever the run asks for.
_MIN_INTERVAL_S_BY_VENDOR = {"primegov.com": 2.0}


class PlatformFetchError(Exception):
    """A request that did not return a usable page."""

    status = "error"


class RobotsDisallowed(PlatformFetchError):
    """The host's robots.txt does not allow this URL for our user agent."""

    status = "robots_disallowed"


class RobotsUnreachable(PlatformFetchError):
    """robots.txt could not be fetched (timeout, connection error). Not a disallow (#1503)."""

    status = "error"


class Blocked(PlatformFetchError):
    """The host answered with bot protection (403/429 or a challenge page)."""

    status = "blocked"


# #3562: vendors that serve every government from one service. Their subdomains are paced, locked and stopped as one
# host, so reading many portals at once never sends two requests to that service side by side.
_SHARED_HOSTS = {
    "vimeo.com": "vimeo.com",  # vimeo.com/api/v2, player.vimeo.com, api.vimeo.com
    "vimeocdn.com": "vimeo.com",
    "primegov.com": "primegov.com",  # #5748: one portal at a time, 2 seconds apart, from one portal to the next too
}


def pace_key(host_or_url: str) -> str:
    """The host a request is paced, locked and stopped on (#3562).

    Usually the hostname itself (``loudoun.granicus.com``, ``webapi.legistar.com``, ``go.boarddocs.com``). A vendor
    whose subdomains are one shared service (Vimeo, PrimeGov) maps them all to one key.
    """
    s = (host_or_url or "").strip().lower()
    host = (urlsplit(s if "//" in s else "https://" + s).hostname or "").lower()
    for suffix, key in _SHARED_HOSTS.items():
        if host == suffix or host.endswith("." + suffix):
            return key
    return host


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme or 'https'}://{(parts.netloc or '').lower()}"


def _public_meeting_host(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(
        host == suffix or host.endswith("." + suffix)
        for suffix in _PUBLIC_MEETING_HOSTS
    )


def _vendor_value(table: dict[str, Any], host: str) -> Any:
    return next((v for suffix, v in table.items() if host == suffix or host.endswith("." + suffix)), None)


def vendor_interval(host: str) -> float:
    """The least seconds between requests to a vendor that has its own floor, else 0."""
    return _vendor_value(_MIN_INTERVAL_S_BY_VENDOR, (host or "").lower()) or 0.0


def vendor_or_host(host: str) -> str:
    """The vendor's domain when it has its own floor (every tenant shares it), else the host."""
    host = (host or "").lower()
    return next((v for v in _MIN_INTERVAL_S_BY_VENDOR if host == v or host.endswith("." + v)), host)


def parse_robots(robots_url: str, status_code: int, text: str) -> RobotFileParser:
    """A parser for a fetched robots.txt, by RFC 9309 (shared with the meeting-source survey, #3048).

    A 5xx means "assume everything is disallowed", a 4xx means no rules, and an HTML page
    served at /robots.txt means no rules. A robots.txt that could not be fetched at all is
    the caller's to handle: it is not a disallow.
    """
    parser = RobotFileParser()
    parser.set_url(robots_url)
    if status_code >= 500:
        parser.disallow_all = True
    elif status_code >= 400:
        parser.allow_all = True
    elif "<html" in text[:500].lower():
        parser.allow_all = True
    else:
        parser.parse(text.splitlines())
    return parser


def robots_allows(parser: RobotFileParser, url: str, agent: str) -> bool:
    """Whether ``agent`` may fetch ``url``, with the AGENTS.md public-meeting-vendor exception.

    A vendor robots.txt that admits only named search engines does not stop a read of the
    government's own public meeting archive on those hosts.
    """
    if parser.can_fetch(agent, url):
        return True
    if _public_meeting_host(url) and any(
        parser.can_fetch(bot, url) for bot in _SEARCH_ENGINES
    ):
        logger.info(
            "public meeting host allows search engines but not crawlers; reading {} as {}",
            url,
            agent,
        )
        return True
    parts = urlsplit(url)
    listed = _vendor_value(_PUBLIC_RECORD_PATHS, (parts.hostname or "").lower())
    if listed and f"{parts.path}?{parts.query}".startswith(listed):
        logger.info("public meeting record, robots.txt disallows every agent; reading {} as {}", url, agent)
        return True
    return False


def robots_crawl_delay(parser: Optional[RobotFileParser], agent: str) -> float:
    """The host's Crawl-delay for ``agent`` in seconds (0 when none or malformed)."""
    if parser is None:
        return 0.0
    try:
        return float(parser.crawl_delay(agent) or 0)
    except Exception:  # noqa: BLE001 - a malformed Crawl-delay is just ignored
        return 0.0


class PoliteClient:
    """GETs that check robots.txt, keep a per-host pace and report blocks honestly."""

    def __init__(
        self,
        client: Optional[httpx.AsyncClient] = None,
        *,
        min_interval_s: float = DEFAULT_MIN_INTERVAL_S,
        timeout_s: float = 30.0,
        user_agent: str = USER_AGENT,
        use_vpn_bypass: bool = True,
        home_line_get: Optional[Callable[[str], Awaitable[httpx.Response]]] = None,
    ) -> None:
        self._owns_client = client is None
        self._client = client or make_scrape_async_client(
            timeout=timeout_s, headers={"User-Agent": user_agent}
        )
        if client is not None:
            self._client.headers["User-Agent"] = user_agent
        self.user_agent = user_agent
        self.min_interval_s = min_interval_s
        self.use_vpn_bypass = use_vpn_bypass
        # The home-line GET for the 403 retry. A client a test passes in gets none unless the test gives one,
        # so tests never reach the network (#3394).
        if home_line_get is not None:
            self._home_line_get: Optional[
                Callable[[str], Awaitable[httpx.Response]]
            ] = home_line_get
        elif self._owns_client:
            self._home_line_get = lambda u: _direct_get(self._client, u, {})
        else:
            self._home_line_get = None
        self._home_line_tried: set[str] = set()
        self._robots: dict[str, Optional[RobotFileParser]] = {}
        self._robots_errors: dict[str, str] = {}
        self._robots_locks: dict[str, asyncio.Lock] = {}
        self._host_locks: dict[str, asyncio.Lock] = {}
        self._last_request: dict[str, float] = {}
        # #3562: hosts (by pace_key) that answered 403/429 or a bot check this run. Nothing more is sent to them.
        self.stopped_hosts: dict[str, str] = {}
        self.requests = 0

    async def __aenter__(self) -> "PoliteClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    # ------------------------------------------------------------------ robots

    async def _raw_get(self, url: str) -> httpx.Response:
        """One paced GET (no robots check); the direct-egress retry applies to city hosts."""
        host = (urlsplit(url).hostname or "").lower()
        # One request at a time per host: the lock is held across the pause and the request (#3562: also when many
        # portals are read at once; vendor subdomains of one service share a key).
        key = pace_key(host)
        lock = self._host_locks.setdefault(key, asyncio.Lock())
        async with lock:
            wait = self._interval(host) - (
                time.monotonic() - self._last_request.get(key, 0.0)
            )
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                if self.use_vpn_bypass:
                    resp = await async_get_with_vpn_bypass(self._client, url)
                else:
                    resp = await self._client.get(url)
            finally:
                self._last_request[key] = time.monotonic()
                self.requests += 1
            if self._should_try_home_line(host, url, resp):
                resp = await self._home_line_once(host, url, resp)
            return resp

    async def render(self, url: str) -> tuple[str, str]:
        """(HTML, final URL) of a page only a browser can build (#5904), in the host's turn like any request.

        For a page :meth:`get` already read, so the robots check has passed. The browser names itself with this client's
        user agent, and is never tried on a host that refused us: a 403, a 429 or a bot check stops the host here too.
        """
        from scrapers.discovery.meetings_playwright_fetch import (
            fetch_html_via_playwright,
        )

        host = (urlsplit(url).hostname or "").lower()
        key = pace_key(host)
        async with self._host_locks.setdefault(key, asyncio.Lock()):
            if key in self.stopped_hosts:
                raise Blocked(f"{url}: not sent; {key} stopped earlier in this run ({self.stopped_hosts[key]})")
            wait = self._interval(host) - (time.monotonic() - self._last_request.get(key, 0.0))
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                html, reason, final = await fetch_html_via_playwright(url, timeout_ms=30_000, user_agent=self.user_agent)
            finally:
                self._last_request[key] = time.monotonic()
                self.requests += 1
            blocked = reason.removeprefix("blocked:") if reason.startswith("blocked:") else challenge_reason(html or "", 200)
            if blocked:
                self.stopped_hosts.setdefault(key, blocked)
                logger.warning("{}: {} in the browser; no more requests to this host this run", key, blocked)
                raise Blocked(f"{url}: {blocked}")
            if not html:
                raise PlatformFetchError(f"{url}: the browser gave no page ({reason})")
            return html, final

    def _should_try_home_line(self, host: str, url: str, resp: httpx.Response) -> bool:
        """A 403 or a bot-check page over the VPN, on a host not yet retried, with a home line to use."""
        if (
            not self.use_vpn_bypass
            or self._home_line_get is None
            or host in self._home_line_tried
        ):
            return False
        from scrapers.youtube.vpn_guard import is_youtube_url

        if is_youtube_url(url) or resp.status_code == 429:
            return False
        body = resp.text if "html" in resp.headers.get("content-type", "") else ""
        return resp.status_code == 403 or bool(challenge_reason(body, resp.status_code))

    async def _home_line_once(
        self, host: str, url: str, blocked: httpx.Response
    ) -> httpx.Response:
        """One retry from the home line, paced like any request; the block stands if it fails too."""
        self._home_line_tried.add(host)
        key = pace_key(host)
        wait = self._interval(host) - (
            time.monotonic() - self._last_request.get(key, 0.0)
        )
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            assert self._home_line_get is not None
            retry = await self._home_line_get(url)
        except httpx.HTTPError as exc:
            logger.info(
                "{}: {} over the VPN; the home line failed too ({!r}); stopping",
                host,
                blocked.status_code,
                exc,
            )
            return blocked
        finally:
            self._last_request[key] = time.monotonic()
            self.requests += 1
        body = retry.text if "html" in retry.headers.get("content-type", "") else ""
        if retry.status_code < 400 and not challenge_reason(body, retry.status_code):
            logger.info(
                "{}: {} over the VPN, {} from the home line; using the home line",
                host,
                blocked.status_code,
                retry.status_code,
            )
            remember_direct_host(url)
            return retry
        logger.warning(
            "{}: {} over the VPN, {} from the home line too; stopping",
            host,
            blocked.status_code,
            retry.status_code,
        )
        return blocked

    def _interval(self, host: str) -> float:
        parser = self._robots.get(f"https://{host}") or self._robots.get(
            f"http://{host}"
        )
        delay = robots_crawl_delay(parser, ROBOT_NAME)
        return max(self.min_interval_s, delay, vendor_interval(host))

    async def robots(self, url: str) -> RobotFileParser:
        origin = _origin(url)
        lock = self._robots_locks.setdefault(origin, asyncio.Lock())
        async with lock:
            if origin not in self._robots:
                self._robots[origin] = await self._load_robots(origin)
        if origin in self._robots_errors:
            raise RobotsUnreachable(
                f"robots.txt unreachable at {origin}: {self._robots_errors[origin]}"
            )
        parser = self._robots[origin]
        assert parser is not None
        return parser

    async def _load_robots(self, origin: str) -> RobotFileParser:
        parser = RobotFileParser()
        robots_url = f"{origin}/robots.txt"
        parser.set_url(robots_url)
        try:
            resp = await self._raw_get(robots_url)
        except httpx.HTTPError as exc:
            logger.info(
                "robots.txt unreachable at {} ({!r}); recording an error, not a disallow",
                origin,
                exc,
            )
            self._robots_errors[origin] = repr(exc)
            parser.disallow_all = True
            return parser
        return parse_robots(robots_url, resp.status_code, resp.text)

    async def allowed(self, url: str) -> bool:
        return robots_allows(await self.robots(url), url, ROBOT_NAME)

    # ------------------------------------------------------------------ GET

    async def get(
        self, url: str, *, allow_status: tuple[int, ...] = ()
    ) -> httpx.Response:
        """GET ``url`` after the robots check. Raises on robots, bot protection and errors.

        ``allow_status`` lists non-2xx codes the caller wants back instead of an error
        (Legistar answers an unconfigured client with a 500 and a JSON message).
        """
        key = pace_key(url)
        if key in self.stopped_hosts:  # #3562: a 403/429 or bot check earlier this run stops the host, not one page
            raise Blocked(f"{url}: not sent; {key} stopped earlier in this run ({self.stopped_hosts[key]})")
        if not await self.allowed(url):
            raise RobotsDisallowed(f"robots.txt disallows {url}")
        try:
            resp = await self._raw_get(url)
        except httpx.HTTPError as exc:
            raise PlatformFetchError(f"{url}: {exc!r}") from exc
        if resp.status_code in allow_status:
            return resp
        ctype = resp.headers.get("content-type", "")
        body = resp.text if "html" in ctype else ""
        reason = challenge_reason(body, resp.status_code)
        if reason:
            self.stopped_hosts.setdefault(key, reason)
            logger.warning("{}: {}; no more requests to this host this run", key, reason)
            raise Blocked(f"{url}: {reason}")
        if resp.status_code >= 400:
            raise PlatformFetchError(f"{url}: HTTP {resp.status_code}")
        return resp
