"""Retry website requests that fail at the network level, outside the VPN (#2014).

Many government sites cut off the TLS handshake from VPN / data-center addresses.
When this machine routes through a VPN, a connection-level failure is retried once
over the home line (the default route's device). Only network failures qualify:
an HTTP answer (403, 429, 404, 500...) is never retried; 403/429 still mean stop.
The retry keeps the caller's headers (the open-navigator identity), timeout and
redirect setting.

Env: ``OPEN_NAVIGATOR_DIRECT_FALLBACK=0`` turns it off; ``OPEN_NAVIGATOR_DIRECT_IFACE``
names the interface instead of auto-detecting it.
"""

from __future__ import annotations

import asyncio
import os
import socket
import ssl
import threading
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from scrapers.net.public_dns import connect_address

_ROUTE_TABLE = Path("/proc/net/route")
_CATCH_ALL_VPN = {"00000000/00000080", "00000080/00000080"}  # 0.0.0.0/1 and 128.0.0.0/1

_lock = threading.Lock()
_direct_clients: dict[str, httpx.Client] = {}
_logged_hosts: set[str] = set()


def _enabled() -> bool:
    return (os.getenv("OPEN_NAVIGATOR_DIRECT_FALLBACK") or "1").strip().lower() not in ("0", "off", "false", "no")


def parse_direct_interface(route_text: str) -> str | None:
    """The default route's device, only when another device holds a /1 catch-all (a VPN)."""
    default: tuple[int, str] | None = None
    vpn_ifaces: set[str] = set()
    for line in route_text.splitlines()[1:]:
        f = line.split()
        if len(f) < 8:
            continue
        iface, dest, mask = f[0], f[1], f[7]
        try:
            metric = int(f[6])
        except ValueError:
            continue
        if dest == "00000000" and mask == "00000000":
            if default is None or metric < default[0]:
                default = (metric, iface)
        elif f"{dest}/{mask}" in _CATCH_ALL_VPN:
            vpn_ifaces.add(iface)
    if default is None:
        return None
    if not any(i != default[1] for i in vpn_ifaces):
        return None
    return default[1]



def direct_interface() -> str | None:
    """The interface to retry on, or None (off, no VPN, or unsupported platform)."""
    if not _enabled():
        return None
    configured = (os.getenv("OPEN_NAVIGATOR_DIRECT_IFACE") or "").strip()
    if configured:
        return configured
    if not hasattr(socket, "SO_BINDTODEVICE"):
        return None
    try:
        text = _ROUTE_TABLE.read_text()
    except OSError:
        return None
    return parse_direct_interface(text)


def direct_transport(iface: str) -> httpx.BaseTransport:
    """A sync transport whose sockets are bound to ``iface`` before connect()."""
    from httpcore._backends.sync import SyncBackend, SyncStream

    class _Backend(SyncBackend):
        def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            import httpcore

            try:
                sa = connect_address(host, port)
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    s.settimeout(timeout)
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, iface.encode())
                    s.connect(sa)
                    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except BaseException:
                    s.close()
                    raise
            except TimeoutError as exc:
                raise httpcore.ConnectTimeout(str(exc)) from exc
            except OSError as exc:
                raise httpcore.ConnectError(str(exc)) from exc
            return SyncStream(s)

    transport = httpx.HTTPTransport()
    transport._pool._network_backend = _Backend()  # type: ignore[attr-defined]
    return transport


def is_connection_failure(exc: BaseException) -> bool:
    """True for network-level failures (handshake cut off, timeout, reset, refused)."""
    if isinstance(exc, httpx.HTTPStatusError):
        return False
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError)):
        return True
    if isinstance(exc, httpx.ReadError):
        return True
    cause = exc.__cause__ or exc.__context__
    if isinstance(exc, (ssl.SSLError, ConnectionError)):
        return True
    return cause is not None and cause is not exc and isinstance(cause, (ssl.SSLError, ConnectionError))


def _host(url: str) -> str:
    return (httpx.URL(url).host or "").lower()


# Owner rule (2026-12-05, #2014): the home-line retry is for civic websites and meeting portals only, never Google,
# YouTube or Gemini (or their CDNs and APIs; Gemini is generativelanguage.googleapis.com / aiplatform.googleapis.com). Those keep failing through the VPN rather than being reached from the home address.
EXCLUDED_HOST_SUFFIXES: tuple[str, ...] = (
    "youtube.com", "youtu.be", "ytimg.com", "googlevideo.com", "youtube-nocookie.com",
    "google.com", "googleapis.com", "googleusercontent.com", "gstatic.com", "ggpht.com",
    "generativelanguage.googleapis.com", "aiplatform.googleapis.com", "google.dev", "gemini.google.com",
)


def is_excluded_host(url: str) -> bool:
    """True for Google / YouTube hosts, which never get the direct retry."""
    host = _host(url)
    return any(host == s or host.endswith("." + s) for s in EXCLUDED_HOST_SUFFIXES)


def _direct_client(iface: str, client: httpx.Client | httpx.AsyncClient, kw: dict[str, Any]) -> httpx.Client:
    timeout = kw.get("timeout", client.timeout)
    follow = kw.get("follow_redirects", client.follow_redirects)
    key = f"{iface}|{timeout!r}|{follow}"
    with _lock:
        c = _direct_clients.get(key)
        if c is None:
            c = httpx.Client(transport=direct_transport(iface), timeout=timeout, follow_redirects=follow)
            _direct_clients[key] = c
    return c


def _retry_direct(client: Any, url: str, kw: dict[str, Any], exc: BaseException) -> httpx.Response:
    iface = direct_interface()
    if iface is None or is_excluded_host(url):
        raise exc
    host = _host(url)
    with _lock:
        first = host not in _logged_hosts
        _logged_hosts.add(host)
    if first:
        logger.info("direct_fallback host={} via {} after {!r}", host, iface, exc)
    headers = dict(client.headers)
    headers.update(kw.get("headers") or {})
    extra = {k: v for k, v in kw.items() if k not in ("timeout", "follow_redirects", "headers")}
    direct = _direct_client(iface, client, kw)
    try:
        return direct.get(url, headers=headers, **extra)
    except httpx.HTTPError as direct_exc:
        exc.direct_failure = direct_exc  # type: ignore[attr-defined]  # what the home-line retry hit (#3689)
        raise exc from None


def get_direct(client: httpx.Client, url: str, **kw: Any) -> httpx.Response | None:
    """``client.get`` from the home line only; None when there is none or the host never gets it (Google, YouTube)."""
    iface = direct_interface()
    if iface is None or is_excluded_host(url):
        return None
    headers = {**client.headers, **(kw.pop("headers", None) or {})}
    direct = _direct_client(iface, client, kw)
    extra = {k: v for k, v in kw.items() if k not in ("timeout", "follow_redirects")}
    return direct.get(url, headers=headers, **extra)


def get_with_direct_fallback(client: httpx.Client, url: str, **kw: Any) -> httpx.Response:
    """``client.get``; on a network-level failure, one retry outside the VPN."""
    try:
        return client.get(url, **kw)
    except Exception as exc:
        if not is_connection_failure(exc):
            raise
        return _retry_direct(client, url, kw, exc)


async def aget_with_direct_fallback(client: httpx.AsyncClient, url: str, **kw: Any) -> httpx.Response:
    """Async variant: the direct retry runs in a worker thread."""
    try:
        return await client.get(url, **kw)
    except Exception as exc:
        if not is_connection_failure(exc):
            raise
        return await asyncio.to_thread(_retry_direct, client, url, kw, exc)
