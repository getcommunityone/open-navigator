"""Look up archive.org's address with public DNS (#5812).

With the VPN on, this machine's own lookup of web.archive.org gives an address that isn't archive.org's, and every
connection to it is cut off or times out, on the VPN and on the home line. So these hosts are looked up with public DNS
(over HTTPS) instead. Only the address changes: the certificate is still checked against the host's own name. When
public DNS doesn't answer, the machine's own lookup is used.
"""

from __future__ import annotations

import ipaddress
import socket
import threading
import time

import httpx
from loguru import logger

RESOLVERS = ("https://cloudflare-dns.com/dns-query", "https://dns.google/resolve")
HOST_SUFFIXES = ("archive.org",)
KEEP_SECONDS = 600.0

_lock = threading.Lock()
_known: dict[str, tuple[float, str | None]] = {}


def _ask(resolver: str, host: str) -> str | None:
    """The first IPv4 address in one resolver's answer."""
    resp = httpx.get(
        resolver, params={"name": host, "type": "A"}, headers={"accept": "application/dns-json"}, timeout=8
    )
    resp.raise_for_status()
    for answer in resp.json().get("Answer") or []:
        if answer.get("type") == 1:
            return str(ipaddress.IPv4Address(answer["data"]))
    return None


def public_address(host: str) -> str | None:
    """``host``'s IPv4 address from public DNS, kept 10 minutes. None for any other host, or when no resolver answers."""
    host = host.lower().rstrip(".")
    if not any(host == s or host.endswith("." + s) for s in HOST_SUFFIXES):
        return None
    with _lock:
        kept = _known.get(host)
        if kept and time.monotonic() - kept[0] < KEEP_SECONDS:
            return kept[1]
        address = None
        for resolver in RESOLVERS:
            try:
                address = _ask(resolver, host)
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                logger.debug("public DNS {}: {}", resolver, type(exc).__name__)
            if address:
                break
        if not address:
            logger.warning("public DNS gave no address for {}; using this machine's own lookup", host)
        _known[host] = (time.monotonic(), address)
        return address


def connect_address(host: str, port: int) -> tuple[str, int]:
    """Where to connect for ``host``: its public DNS address when we ask for one, else this machine's own lookup."""
    address = public_address(host)
    if address:
        return address, port
    return socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)[0][4]


def public_dns_transport() -> httpx.HTTPTransport:
    """An ordinary transport that connects to the public DNS address. The name in the request and in TLS stays the host's."""
    from httpcore._backends.sync import SyncBackend

    class _Backend(SyncBackend):
        def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            return super().connect_tcp(public_address(host) or host, port, timeout, local_address, socket_options)

    transport = httpx.HTTPTransport()
    transport._pool._network_backend = _Backend()  # type: ignore[attr-defined]
    return transport


def public_dns_async_transport() -> httpx.AsyncHTTPTransport:
    """The same for an ``httpx.AsyncClient`` (#5880): the API shows files archive.org saved."""
    import asyncio

    from httpcore._backends.auto import AutoBackend

    class _Backend(AutoBackend):
        async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            address = await asyncio.to_thread(public_address, host)
            return await super().connect_tcp(address or host, port, timeout, local_address, socket_options)

    transport = httpx.AsyncHTTPTransport()
    transport._pool._network_backend = _Backend()  # type: ignore[attr-defined]
    return transport
