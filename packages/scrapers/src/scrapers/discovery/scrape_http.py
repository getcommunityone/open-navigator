"""
HTTP helpers for jurisdiction / meeting scrapers.

When ``HTTP_PROXY`` / ``HTTPS_PROXY`` / ``ALL_PROXY`` / ``SCRAPE_HTTPS_PROXY`` route
traffic through a VPN or SOCKS listener, some ``.gov`` sites fail (403, timeouts, TLS).
Set ``SCRAPE_VPN_BYPASS_RETRY=true`` (default) to automatically retry once on **direct
egress** (``trust_env=False``, no proxy) before callers fall back to Playwright.

A full-tunnel VPN (Surfshark, on Windows or in WSL's mirrored networking) is not a
proxy: turning proxies off still leaves through the tunnel. When the route table
has a VPN split-default route (``0.0.0.0/1``), the direct retry binds its socket to
the interface of the ordinary default route instead (the home connection, e.g.
``eth3``), so it really leaves outside the VPN. A host that answered only that way
is remembered and tried direct first after that, in this run and later ones
(``SCRAPE_DIRECT_HOSTS_FILE``). Where binding to an interface isn't possible
(native Windows, a VPN kill switch), ``SCRAPE_DIRECT_PROXY`` names a proxy for the
direct retry instead: for example a local proxy run by a program the VPN client
bypasses (#767).

A 200 response is not always a success: a firewall's block page or a near-empty
page shell gets the same one-shot direct retry (``looks_blocked_or_partial``).

YouTube hosts (youtube.com, youtu.be, ytimg, googlevideo) are the exception: the
home connection must never reach them (#488). For those URLs
``async_get_with_vpn_bypass`` checks ``scrapers.youtube.vpn_guard.require_vpn`` and
makes one normal request, with no direct-to-home retry. City websites keep the retry.

Environment:
  SCRAPE_VPN_BYPASS_RETRY — ``true`` / ``false`` (default ``true``)
  SCRAPE_HTTPS_PROXY — optional explicit proxy for the *first* attempt only
  DISCOVERY_HTTPS_PROXY — alias for SCRAPE_HTTPS_PROXY
  SCRAPE_DIRECT_INTERFACE — interface for direct egress (default: detected when a
    VPN tunnel is up; ``off`` disables binding)
  SCRAPE_DIRECT_PROXY — proxy URL for the direct retry, used instead of binding
  SCRAPE_DIRECT_HOSTS_FILE — where hosts that answered only outside the VPN are kept
    (default ``data/cache/scrape_direct_hosts.json``; ``off`` keeps them in memory only)
"""

from __future__ import annotations

import json
import os
import re
import socket
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Union
from urllib.parse import urlsplit

import httpx

from loguru import logger

_PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "WIKIDATA_HTTPS_PROXY",
    "SCRAPE_HTTPS_PROXY",
    "DISCOVERY_HTTPS_PROXY",
)


def scrape_vpn_bypass_retry_enabled() -> bool:
    v = (os.getenv("SCRAPE_VPN_BYPASS_RETRY") or "true").strip().lower()
    return v not in ("0", "false", "no", "off")


def scrape_explicit_proxy_url() -> Optional[str]:
    for key in ("SCRAPE_HTTPS_PROXY", "DISCOVERY_HTTPS_PROXY"):
        v = (os.getenv(key) or "").strip()
        if v:
            return v
    return None


_ROUTE_TABLE = Path("/proc/net/route")
# Hosts that answered only outside the VPN in this process; tried direct first.
_DIRECT_FIRST_HOSTS: set[str] = set()


def parse_direct_interface(route_table: str) -> Optional[str]:
    """The ordinary default route's interface when a VPN split-default route is up.

    A VPN client that captures all traffic usually adds ``0.0.0.0/1`` and
    ``128.0.0.0/1`` routes, which beat the ``0.0.0.0/0`` default without removing
    it. Returns ``None`` when there is no such tunnel (direct already means direct).
    """
    tunnel_ifaces: set[str] = set()
    defaults: list[tuple[int, str]] = []
    for line in route_table.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 8:
            continue
        iface, dest, gateway, metric, mask = cols[0], cols[1], cols[2], cols[6], cols[7]
        if dest == "00000000" and mask == "00000080":  # 0.0.0.0/1 (little-endian hex)
            tunnel_ifaces.add(iface)
        elif dest == "00000000" and mask == "00000000" and gateway != "00000000":
            try:
                defaults.append((int(metric), iface))
            except ValueError:
                continue
    if not tunnel_ifaces:
        return None
    for _metric, iface in sorted(defaults):
        if iface not in tunnel_ifaces:
            return iface
    return None


@lru_cache(maxsize=1)
def direct_egress_interface() -> Optional[str]:
    """Interface the direct retry binds to, or ``None`` to just turn proxies off."""
    configured = (os.getenv("SCRAPE_DIRECT_INTERFACE") or "").strip()
    if configured.lower() in ("off", "none", "0", "false"):
        return None
    if configured:
        return configured
    if not hasattr(socket, "SO_BINDTODEVICE"):
        return None
    try:
        iface = parse_direct_interface(_ROUTE_TABLE.read_text())
    except OSError:
        return None
    if iface:
        logger.info("scrape_direct_interface detected VPN tunnel; direct egress via {}", iface)
    return iface


def home_line_available() -> bool:
    """True when a direct-egress request really leaves outside the VPN (#3561).

    That is when a VPN tunnel is up and its home interface is known, or ``SCRAPE_DIRECT_PROXY`` names a proxy the VPN
    client bypasses. Without either, "direct" takes the same route as the first try, so a retry would only repeat it.
    """
    return bool(direct_egress_interface() or (os.getenv("SCRAPE_DIRECT_PROXY") or "").strip())


class _InterfaceBoundBackend:
    """httpcore network backend that binds each socket to ``iface`` *before* connecting.

    httpx's own ``socket_options`` are applied after the connection is made, so the
    connection has already gone through the VPN. This binds first, as
    ``curl --interface`` does.
    """

    def __init__(self, iface: str) -> None:
        import httpcore

        self._iface = iface.encode()
        self._fallback = httpcore.AnyIOBackend()

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        import asyncio

        import anyio
        import anyio.abc
        import httpcore
        from httpcore._backends.anyio import AnyIOStream

        loop = asyncio.get_running_loop()
        try:
            with anyio.fail_after(timeout):
                infos = await loop.getaddrinfo(host, port, family=socket.AF_INET, type=socket.SOCK_STREAM)
                last: Optional[BaseException] = None
                for family, type_, proto, _canon, addr in infos:
                    sock = socket.socket(family, type_, proto)
                    try:
                        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, self._iface)
                        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                        sock.setblocking(False)
                        await loop.sock_connect(sock, addr)
                    except OSError as exc:
                        sock.close()
                        last = exc
                        continue
                    return AnyIOStream(await anyio.abc.SocketStream.from_socket(sock))
                raise last or OSError(f"no IPv4 address for {host}")
        except TimeoutError as exc:
            raise httpcore.ConnectTimeout(str(exc)) from exc
        except OSError as exc:
            raise httpcore.ConnectError(str(exc)) from exc

    async def connect_unix_socket(self, *args, **kwargs):
        return await self._fallback.connect_unix_socket(*args, **kwargs)

    async def sleep(self, seconds: float) -> None:
        await self._fallback.sleep(seconds)


def interface_bound_transport(iface: str) -> httpx.AsyncHTTPTransport:
    """An httpx transport whose connections leave through ``iface``."""
    transport = httpx.AsyncHTTPTransport()
    # httpx has no public hook for the network backend; the pool's is swapped.
    transport._pool._network_backend = _InterfaceBoundBackend(iface)  # type: ignore[attr-defined]
    return transport


class DeadHostSkipped(httpx.ConnectError):
    """Raised instead of a request to a host that already failed DNS or connect this run (#3689)."""


_DNS_NEEDLES = (
    "name or service not known",
    "temporary failure in name resolution",
    "nodename nor servname",
    "getaddrinfo failed",
    "no address associated",
)
_dead_hosts: set[str] = set()


def is_dead_host_failure(exc: BaseException) -> bool:
    """True for a DNS failure or a connect timeout (not a reset, a refusal, a TLS cut or a read timeout)."""
    import socket

    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        if isinstance(cur, httpx.ConnectTimeout) and not isinstance(cur, DeadHostSkipped):
            return True
        if isinstance(cur, socket.gaierror):
            return True
        if (
            isinstance(cur, httpx.ConnectError)
            and not isinstance(cur, DeadHostSkipped)
            and any(n in str(cur).lower() for n in _DNS_NEEDLES)
        ):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


# A site's own search only. A page's search box can point at Google or Bing (a custom search form): discovery
# never fetches a search engine (#3689, AGENTS.md "Scraping").
_SEARCH_ENGINE_HOSTS = (
    "google", "bing.com", "duckduckgo.com", "yahoo.com", "baidu.com", "yandex", "ecosia.org",
    "startpage.com", "ask.com",
)


def is_search_engine_url(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    if not host:
        return False
    labels = host.split(".")
    for h in _SEARCH_ENGINE_HOSTS:
        if "." in h:
            if host == h or host.endswith("." + h):
                return True
        elif h in labels[:-1] or (len(labels) > 1 and labels[-2] == h):
            return True
    return False


def host_is_dead(url: str) -> bool:
    return _host(url) in _dead_hosts


def reset_dead_hosts() -> None:
    """Forget every dead host (tests, a new run)."""
    _dead_hosts.clear()


def mark_host_dead_if_route_up(url: str, exc: BaseException) -> bool:
    """Mark ``url``'s host dead for this run, but only when the VPN route is confirmed up.

    A VPN flap makes good hosts fail DNS and connect too, so ``require_vpn`` (which re-checks through a flap)
    must pass first. When it raises, nothing is marked and the next request tries the host again.
    """
    host = _host(url)
    if not host or host in _dead_hosts:
        return False
    from scrapers.youtube.vpn_guard import require_vpn

    try:
        require_vpn()
    except Exception as route_exc:  # noqa: BLE001 - route down or unknown: do not blame the host
        logger.info("dead_host_not_marked host={} route_unconfirmed={!r}", host, route_exc)
        return False
    _dead_hosts.add(host)
    logger.info("dead_host_marked host={} after {!r}; skipped for the rest of this run", host, exc)
    return True


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


_SAVED_HOSTS_LOADED = False


def _hosts_file() -> Path | None:
    raw = (os.getenv("SCRAPE_DIRECT_HOSTS_FILE") or "data/cache/scrape_direct_hosts.json").strip()
    if raw.lower() in ("", "0", "off", "false", "no"):
        return None
    path = Path(raw).expanduser()
    if path.is_absolute():
        return path
    try:  # a relative path is under the repo root, wherever the run started
        from core_lib.paths import repo_root

        return repo_root(__file__) / path
    except Exception:  # noqa: BLE001 - core_lib missing or no repo marker: use the working directory
        return path


def _read_saved_hosts(path: Path) -> set[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return set()
    except (OSError, ValueError) as exc:
        logger.warning("scrape_direct_hosts_file unreadable path={} err={!r}", path, exc)
        return set()
    return {str(h).lower() for h in data if isinstance(h, str) and h.strip()} if isinstance(data, list) else set()


def _load_saved_hosts() -> None:
    global _SAVED_HOSTS_LOADED
    if _SAVED_HOSTS_LOADED:
        return
    _SAVED_HOSTS_LOADED = True
    path = _hosts_file()
    if path is not None:
        _DIRECT_FIRST_HOSTS.update(_read_saved_hosts(path))


def _reset_saved_hosts_state() -> None:
    """Tests: forget that the saved hosts were loaded, so the next check reads the file again."""
    global _SAVED_HOSTS_LOADED
    _SAVED_HOSTS_LOADED = False


def remember_direct_host(url: str) -> None:
    host = _host(url)
    if not host:
        return
    _load_saved_hosts()
    is_new = host not in _DIRECT_FIRST_HOSTS
    _DIRECT_FIRST_HOSTS.add(host)
    path = _hosts_file()
    if not is_new or path is None:
        return
    try:
        merged = sorted(_read_saved_hosts(path) | {host})  # merge, so parallel runs don't drop each other's hosts
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(merged, indent=0) + "\n", encoding="utf-8")
    except OSError as exc:
        logger.warning("scrape_direct_hosts_file not saved path={} err={!r}", path, exc)


def prefers_direct(url: str) -> bool:
    _load_saved_hosts()
    return _host(url) in _DIRECT_FIRST_HOSTS


# Lowercase text that marks a firewall or bot-check page served with status 200 (#767).
BLOCK_PAGE_MARKERS = (
    "access denied",
    "attention required",
    "cf-chl",
    "cf_chl",
    "captcha",
    "request blocked",
    "reference #",
    "checking your browser",
    "just a moment",
    "pardon our interruption",
    "web application firewall",
)
_BLOCK_PAGE_MAX_BYTES = 20_000  # block pages are small; a marker in a large page is ordinary content
_PARTIAL_MAX_BYTES = 2_048
_MIN_VISIBLE_WORDS = 30
_MIN_LINKS = 3
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_STRIP = re.compile(r"<script.*?</script>|<style.*?</style>|<[^>]+>", re.IGNORECASE | re.DOTALL)


def looks_blocked_or_partial(response: httpx.Response) -> bool:
    """True when a successful HTML response is a block page or a near-empty shell (#767).

    Non-HTML content (PDF, JSON, images), error statuses and responses without a
    content type are never judged here, and a response it can't read is never judged:
    the detector must never break a fetch.
    """
    try:
        if not 200 <= int(response.status_code) < 300:
            return False
        headers = getattr(response, "headers", None) or {}
        ctype = str(headers.get("content-type") or "").lower()
        if "html" not in ctype:
            return False
        body = response.content or b""
        text = (response.text or "") if body else ""
    except Exception:  # noqa: BLE001 - an httpx-like stand-in without the usual fields
        return False
    lower = text.lower()
    title = _TITLE.search(text)
    title_text = (title.group(1) if title else "").lower()
    if any(m in title_text for m in BLOCK_PAGE_MARKERS):
        return True
    if len(body) <= _BLOCK_PAGE_MAX_BYTES and any(m in lower for m in BLOCK_PAGE_MARKERS):
        return True
    if len(body) < _PARTIAL_MAX_BYTES or not title:
        return True
    words = len(_STRIP.sub(" ", text).split())
    links = len(re.findall(r"<a\s", text, re.IGNORECASE))
    return words < _MIN_VISIBLE_WORDS and links < _MIN_LINKS


def env_proxy_is_configured() -> bool:
    if scrape_explicit_proxy_url():
        return True
    return any((os.getenv(k) or "").strip() for k in _PROXY_ENV_KEYS)


def is_scrape_transport_or_vpn_failure(
    *,
    status_code: Optional[int] = None,
    exc: Optional[BaseException] = None,
) -> bool:
    """True when a one-shot direct-egress retry is worth trying."""
    if status_code is not None:
        # 429 is not here (#1081): "too many requests" means slow down, never try from another address.
        # 403 is not here either (#1474): a block means stop, not retry from another interface.
        if status_code in (407, 502, 503, 504):
            return True
    if exc is None:
        return False
    if isinstance(exc, httpx.TimeoutException):
        return True
    if isinstance(exc, httpx.RequestError):
        msg = str(exc).lower()
        needles = (
            "proxy",
            "socks",
            "tunnel",
            "connection refused",
            "connection reset",
            "network unreachable",
            "certificate",
            "ssl",
            "eof",
            "aborted",
            "name or service not known",
            "temporary failure",
        )
        return any(n in msg for n in needles)
    return False


def _client_timeout_and_headers(
    client: httpx.AsyncClient,
    kwargs: Mapping[str, Any],
) -> tuple[Any, Optional[Dict[str, str]], bool]:
    timeout = kwargs.get("timeout", client.timeout)
    raw_headers = kwargs.get("headers")
    if raw_headers is not None:
        headers = dict(raw_headers)
    elif client.headers is not None:
        headers = dict(client.headers)
    else:
        headers = None
    follow_redirects = bool(kwargs.get("follow_redirects", client.follow_redirects))
    return timeout, headers, follow_redirects


def _passthrough_get_kwargs(kwargs: Mapping[str, Any]) -> Dict[str, Any]:
    skip = {"timeout", "headers", "follow_redirects"}
    return {k: v for k, v in kwargs.items() if k not in skip}


def make_scrape_async_client(
    *,
    timeout: Union[float, httpx.Timeout] = 20.0,
    headers: Optional[Dict[str, str]] = None,
    follow_redirects: bool = True,
    direct_egress: bool = False,
    limits: Optional[httpx.Limits] = None,
) -> httpx.AsyncClient:
    """
    Build an ``httpx.AsyncClient`` for scraping.

    ``direct_egress=True`` — ignore proxy env (bypass VPN/local SOCKS).
    Otherwise uses ``SCRAPE_HTTPS_PROXY`` when set, else ``trust_env=True``.
    """
    kw: Dict[str, Any] = {
        "timeout": timeout,
        "follow_redirects": follow_redirects,
    }
    if limits is not None:
        kw["limits"] = limits
    if headers:
        kw["headers"] = headers
    if direct_egress:
        kw["trust_env"] = False
        kw["proxy"] = None
        direct_proxy = (os.getenv("SCRAPE_DIRECT_PROXY") or "").strip()
        if direct_proxy:
            kw["proxy"] = direct_proxy  # a proxy the VPN client bypasses (#767)
        else:
            iface = direct_egress_interface()
            if iface:
                kw["transport"] = interface_bound_transport(iface)
    else:
        explicit = scrape_explicit_proxy_url()
        if explicit:
            kw["proxy"] = explicit
            kw["trust_env"] = False
        else:
            kw["trust_env"] = True
    return httpx.AsyncClient(**kw)


def _env_float(name: str, default: float) -> float:
    try:
        return float((os.getenv(name) or "").strip() or default)
    except ValueError:
        return default


def retry_after_seconds(response: httpx.Response, attempt: int) -> float:
    """How long to wait after a 429 (#1081): the site's Retry-After (seconds or an HTTP date) when it sends one,
    else an exponential back-off (``SCRAPE_429_BASE_SECONDS`` x 2^attempt). Capped at ``SCRAPE_429_MAX_WAIT_SECONDS``."""
    cap = _env_float("SCRAPE_429_MAX_WAIT_SECONDS", 120.0)
    raw = (response.headers.get("retry-after") or "").strip()
    wait: Optional[float] = None
    if raw:
        try:
            wait = float(raw)
        except ValueError:
            try:
                from datetime import datetime, timezone
                from email.utils import parsedate_to_datetime

                when = parsedate_to_datetime(raw)
                if when.tzinfo is None:
                    when = when.replace(tzinfo=timezone.utc)
                wait = (when - datetime.now(timezone.utc)).total_seconds()
            except (TypeError, ValueError, IndexError, OverflowError):
                wait = None
    if wait is None:
        wait = _env_float("SCRAPE_429_BASE_SECONDS", 5.0) * (2 ** attempt)
    return max(0.0, min(wait, cap))


async def _respect_429(response: httpx.Response, again, url: str) -> httpx.Response:
    """On 429, give the 429 back and move on (default), or, when ``SCRAPE_429_MAX_RETRIES`` > 0, wait as the site asks
    and retry the same way (same route) up to that many times. Never switches route (#1081)."""
    import asyncio

    retries = int(_env_float("SCRAPE_429_MAX_RETRIES", 0))  # default: move on, never hammer (#1081)
    attempt = 0
    while response.status_code == 429 and attempt < retries:
        wait = retry_after_seconds(response, attempt)
        logger.info("scrape_rate_limited url={!r} attempt={} wait_s={:.1f}", url, attempt + 1, wait)
        await asyncio.sleep(wait)
        response = await again()
        attempt += 1
    if response.status_code == 429:
        logger.warning("scrape_rate_limited_gave_up url={!r} after {} retries", url, retries)
    return response


async def _direct_get(
    client: httpx.AsyncClient,
    url: str,
    kwargs: Mapping[str, Any],
) -> httpx.Response:
    timeout, headers, follow_redirects = _client_timeout_and_headers(client, kwargs)
    extra = _passthrough_get_kwargs(kwargs)
    async with make_scrape_async_client(
        timeout=timeout,
        headers=headers,
        follow_redirects=follow_redirects,
        direct_egress=True,
    ) as bypass:
        return await bypass.get(url, **extra)


async def async_get_with_vpn_bypass(
    client: httpx.AsyncClient,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    """The shared website GET, plus the network-level direct retry (#2014).

    A connection-level failure that survives the retries below gets one more try
    over the home line (``scrapers.net.direct``). YouTube hosts never do.
    """
    from scrapers.net.direct import _retry_direct, is_connection_failure
    from scrapers.youtube.vpn_guard import is_youtube_url

    if not is_youtube_url(url) and host_is_dead(url):
        raise DeadHostSkipped(f"host {_host(url)} failed DNS or connect earlier in this run; skipped")
    try:
        return await _async_get_with_vpn_bypass(client, url, **kwargs)
    except Exception as exc:  # noqa: BLE001
        if is_youtube_url(url) or not is_connection_failure(exc):
            raise
        import asyncio

        try:
            return await asyncio.to_thread(_retry_direct, client, url, kwargs, exc)
        except Exception as final_exc:  # noqa: BLE001
            # The one home-line retry failed too. Only a DNS failure or connect timeout, with the
            # route confirmed up, marks the host dead for the run (#3689).
            if is_dead_host_failure(exc) or is_dead_host_failure(final_exc):
                mark_host_dead_if_route_up(url, final_exc)
            raise


async def _async_get_with_vpn_bypass(
    client: httpx.AsyncClient,
    url: str,
    **kwargs: Any,
) -> httpx.Response:
    """
    GET ``url``; on VPN/proxy-ish failure, retry once without proxy env.

    A YouTube URL is never retried on the home connection: it needs the VPN
    (``VpnRequiredError`` otherwise) and gets a single request on the default route.
    """
    from scrapers.youtube.vpn_guard import is_youtube_url, require_vpn

    if is_youtube_url(url):
        require_vpn()
        return await client.get(url, **kwargs)

    if not scrape_vpn_bypass_retry_enabled():
        return await client.get(url, **kwargs)

    if prefers_direct(url):
        try:
            direct = await _direct_get(client, url, kwargs)
            if direct.status_code == 429:
                # Rate-limited on the route this host uses: back off there, never fall through to another route.
                return await _respect_429(direct, lambda: _direct_get(client, url, kwargs), url)
            # A host saved in an earlier run must not be stuck outside the VPN once the
            # direct route starts failing (#767): an error or a block page falls through.
            if direct.status_code < 400 and not looks_blocked_or_partial(direct):
                return direct
            logger.info(
                "scrape_direct_first_unusable url={!r} status={}; trying the normal route",
                url,
                direct.status_code,
            )
        except Exception as exc:  # noqa: BLE001 - fall back to the normal route
            logger.debug("scrape_direct_first failed url={!r}: {!r}", url, exc)

    try:
        response = await client.get(url, **kwargs)
    except Exception as exc:
        if not is_scrape_transport_or_vpn_failure(exc=exc):
            raise
        logger.info(
            "scrape_vpn_bypass_retry url={url!r} reason=exception detail={detail!r}",
            url=url,
            detail=exc,
        )
        bypass_resp = await _direct_get(client, url, kwargs)
        if bypass_resp.status_code < 400:
            remember_direct_host(url)
        return bypass_resp

    if response.status_code == 429:
        return await _respect_429(response, lambda: client.get(url, **kwargs), url)

    if is_scrape_transport_or_vpn_failure(status_code=response.status_code):
        logger.info(
            "scrape_vpn_bypass_retry url={url!r} reason=http_status status={status}",
            url=url,
            status=response.status_code,
        )
        try:
            bypass_resp = await _direct_get(client, url, kwargs)
        except Exception:
            return response
        if bypass_resp.status_code < response.status_code or (
            bypass_resp.status_code == 200 and response.status_code != 200
        ):
            logger.info(
                "scrape_vpn_bypass_ok url={url!r} before={before} after={after}",
                url=url,
                before=response.status_code,
                after=bypass_resp.status_code,
            )
            if bypass_resp.status_code < 400:
                remember_direct_host(url)
            return bypass_resp
        return response

    if looks_blocked_or_partial(response):
        logger.info("scrape_vpn_bypass_retry url={url!r} reason=block_or_partial_page", url=url)
        try:
            bypass_resp = await _direct_get(client, url, kwargs)
        except Exception:  # noqa: BLE001 - keep what the normal route gave
            return response
        if bypass_resp.status_code < 400 and not looks_blocked_or_partial(bypass_resp):
            logger.info("scrape_vpn_bypass_ok url={url!r} reason=block_or_partial_page", url=url)
            remember_direct_host(url)
            return bypass_resp
        return response

    return response
