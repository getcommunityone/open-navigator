"""Skip a town's own website for a while after it fails DNS or connect (#3689).

Opt-in: only channel discovery's fetches of a town's own site use :func:`async_get_town_site`. The platform readers,
the YouTube API and every other user of ``scrape_http.async_get_with_vpn_bypass`` keep their behaviour.

A host is marked only when every guard holds:

* it is not an API or shared vendor host (YouTube, Google APIs, Legistar, Vimeo, Granicus and similar);
* the failure survived the one home-line retry (#2555) and both attempts were a DNS failure or a connect timeout;
* a check run at that moment, not a cached one, shows a known-good host resolving and connecting, and the VPN
  route was up before and after it. A short DNS or VPN outage therefore marks nothing;
* the mark expires (``DEAD_HOST_TTL_SECONDS``, default 20 minutes).

Concurrent failures share one check. The check runs in a worker thread and never waits out a VPN flap.

The same fetch gives a town's site its one home-line retry (#5779): a 403 or a bot check over the VPN is asked once
more from the home line, once per host (owner rule, #2555; AGENTS.md "Government sites"). A second refusal stands, a 429
never gets it, and neither does an API or shared vendor host.
"""

from __future__ import annotations

import asyncio
import os
import socket
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

import httpx
from loguru import logger

from scrapers.discovery.browser_block import blocked_reason
from scrapers.discovery.scrape_http import (
    _direct_get,
    async_get_with_vpn_bypass,
    home_line_available,
    prefers_direct,
    remember_direct_host,
)

DEFAULT_TTL_SECONDS = 20 * 60
HOME_LINE_PAUSE_SECONDS = 2.0  # between the refusal and the one home-line retry (#5779)
# Government hosts that resolve and accept TCP on 443 from anywhere; used only to test the route, never fetched.
PROBE_HOSTS = ("www.usa.gov", "www.census.gov", "www.irs.gov")
PROBE_TIMEOUT_SECONDS = 5.0

# API and shared vendor hosts: one failure there is never "this town's site is dead".
NEVER_MARK_SUFFIXES = (
    "googleapis.com", "google.com", "youtube.com", "youtu.be", "ytimg.com", "googlevideo.com", "gstatic.com",
    "ggpht.com", "googleusercontent.com", "youtube-nocookie.com", "vimeo.com", "granicus.com", "legistar.com",
    "civicplus.com", "civicclerk.com", "iqm2.com", "swagit.com", "civicweb.net", "escribemeetings.com",
    "primegov.com", "boarddocs.com", "municode.com", "cablecast.tv", "novusagenda.com", "suiteonemedia.com",
    "townhallstreams.com", "boxcast.com", "boxcast.tv", "zoom.us", "facebook.com", "fbcdn.net",
    "huggingface.co", "neon.tech", "databricks.com", "azure.com", "windows.net", "amazonaws.com", "github.com",
)

_DNS_NEEDLES = (
    "name or service not known",
    "temporary failure in name resolution",
    "nodename nor servname",
    "getaddrinfo failed",
    "no address associated",
    "errno -2]",
    "errno -3]",
)


class DeadHostSkipped(httpx.ConnectError):
    """Raised instead of a request to a host marked dead (#3689)."""


_clock: Callable[[], float] = time.monotonic
_dead_until: dict[str, float] = {}
_home_line_tried: set[str] = set()  # hosts that had their one home-line retry this run (#5779)
_inflight: asyncio.Future[bool] | None = None
_inflight_loop: asyncio.AbstractEventLoop | None = None


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def ttl_seconds() -> float:
    try:
        return float(os.getenv("DEAD_HOST_TTL_SECONDS") or DEFAULT_TTL_SECONDS)
    except ValueError:
        return float(DEFAULT_TTL_SECONDS)


def is_markable_host(url: str) -> bool:
    """False for an API or shared vendor host, which is never marked."""
    from scrapers.net.direct import is_excluded_host

    host = _host(url)
    if not host or is_excluded_host(url):
        return False
    return not any(host == s or host.endswith("." + s) for s in NEVER_MARK_SUFFIXES)


def is_dead_host_failure(exc: BaseException) -> bool:
    """One exception (not its chain): a DNS failure or a connect timeout. A reset, refusal, TLS cut or read timeout
    is not."""
    if isinstance(exc, DeadHostSkipped):
        return False
    if isinstance(exc, (httpx.ConnectTimeout, socket.gaierror)):
        return True
    if isinstance(exc, httpx.ConnectError):
        cause = exc.__cause__
        if isinstance(cause, socket.gaierror):
            return True
        return any(n in str(exc).lower() for n in _DNS_NEEDLES)
    return False


def host_is_dead(url: str) -> bool:
    host = _host(url)
    until = _dead_until.get(host)
    if until is None:
        return False
    if _clock() >= until:
        _dead_until.pop(host, None)  # the mark expired: try the host again
        return False
    return True


def reset_dead_hosts() -> None:
    """Forget every mark and any in-flight check (tests, a new run)."""
    global _inflight, _inflight_loop
    _dead_until.clear()
    _home_line_tried.clear()
    _inflight = None
    _inflight_loop = None


def _probe_once() -> bool:
    """True when a known-good host resolves and accepts a connection now."""
    for host in PROBE_HOSTS:
        try:
            with socket.create_connection((host, 443), timeout=PROBE_TIMEOUT_SECONDS):
                return True
        except OSError:
            continue
    return False


def _vpn_route_up() -> bool:
    """The VPN route is up right now (no waiting through a flap). Always true when the VPN is not required."""
    from scrapers.youtube import vpn_guard

    if not vpn_guard.vpn_required():
        return True
    try:
        return bool(vpn_guard.vpn_status()["vpn_up"])
    except Exception:  # noqa: BLE001 - unknown: do not blame the host
        return False


def route_is_healthy() -> bool:
    """Blocking. VPN up, then a known-good host reachable, then VPN still up: the route did not flap meanwhile."""
    return _vpn_route_up() and _probe_once() and _vpn_route_up()


async def _run_check() -> bool:
    try:
        return await asyncio.to_thread(route_is_healthy)
    except Exception:  # noqa: BLE001
        return False


async def _confirm_route() -> bool:
    """One health check shared by every failure that arrives while it runs; never on the event loop.

    The check is its own task, awaited through ``asyncio.shield``: cancelling one caller (a timeout in the
    pipeline) leaves the check running for the others, and the slot is cleared when the task ends.
    """
    global _inflight, _inflight_loop
    loop = asyncio.get_running_loop()
    task = _inflight
    if task is None or _inflight_loop is not loop or task.done():
        task = loop.create_task(_run_check())
        _inflight, _inflight_loop = task, loop

        def _clear(t: asyncio.Future[bool]) -> None:
            global _inflight, _inflight_loop
            if _inflight is t:
                _inflight, _inflight_loop = None, None

        task.add_done_callback(_clear)
    return await asyncio.shield(task)


async def mark_host_dead_if_route_healthy(url: str, exc: BaseException) -> bool:
    host = _host(url)
    if not is_markable_host(url) or host_is_dead(url):
        return False
    if not await _confirm_route():
        logger.info("dead_host_not_marked host={} route_or_dns_unhealthy_now", host)
        return False
    _dead_until[host] = _clock() + ttl_seconds()
    logger.info("dead_host_marked host={} for {:.0f}s after {!r}", host, ttl_seconds(), exc)
    return True


def _refusal(response: Any) -> str | None:
    """``http_403`` / ``http_429`` / ``challenge:<name>`` when the site turned us away, else None."""
    headers = getattr(response, "headers", None)
    return blocked_reason(
        getattr(response, "status_code", None),
        getattr(response, "text", "") or "",
        dict(headers) if headers else None,
    )


async def _home_line_once(client: httpx.AsyncClient, url: str, refused: Any, kwargs: dict[str, Any]) -> Any:
    """``refused``, or the page from the home line when the VPN was the reason a town's site turned us away (#5779)."""
    why = _refusal(refused)
    host = _host(url)
    if (
        why is None
        or why == "http_429"  # slow down: never ask from another address
        or host in _home_line_tried
        or not is_markable_host(url)
        or prefers_direct(url)  # the home line was already the first route
        or not home_line_available()
    ):
        return refused
    _home_line_tried.add(host)
    await asyncio.sleep(HOME_LINE_PAUSE_SECONDS)
    try:
        retry = await _direct_get(client, url, kwargs)
    except Exception as exc:  # noqa: BLE001 - keep what the VPN route answered
        logger.info("{}: {} over the VPN; the home line failed too ({!r})", host, why, exc)
        return refused
    if _refusal(retry) or retry.status_code >= 400:
        logger.info("{}: {} over the VPN, {} from the home line too; stopping", host, why, retry.status_code)
        return refused
    logger.info("{}: {} over the VPN, read from the home line", host, why)
    remember_direct_host(url)
    return retry


async def async_get_town_site(client: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
    """``async_get_with_vpn_bypass`` for a town's own website, with dead-host skipping (opt-in, #3689)
    and the one home-line retry for a refusal (#5779)."""
    if host_is_dead(url):
        raise DeadHostSkipped(f"host {_host(url)} failed DNS or connect a moment ago; skipped")
    try:
        response = await async_get_with_vpn_bypass(client, url, **kwargs)
    except Exception as exc:
        direct = getattr(exc, "direct_failure", None)
        if is_dead_host_failure(exc) and (direct is None or is_dead_host_failure(direct)):
            await mark_host_dead_if_route_healthy(url, exc)
        raise
    return await _home_line_once(client, url, response, kwargs)
