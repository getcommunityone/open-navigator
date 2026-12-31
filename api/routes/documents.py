"""
PDF document proxy for inline rendering.

The frontend renders meeting agenda/minutes PDFs inline (react-pdf), which fetches
the file bytes client-side. Government document hosts (Legistar, Granicus, SuiteOne)
rarely send CORS headers, so a direct browser fetch fails. This endpoint proxies the
bytes through the API so, to the browser, the document is same-origin.

SSRF guard: only URLs that already exist in public.event_meeting_document.document_url or
public.meeting_official_document.document_url are proxied — the client cannot make the server fetch an arbitrary URL.
"""
from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse

import asyncpg
import httpx
from core_lib.http import USER_AGENT
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from loguru import logger
from opentelemetry import trace

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/document", tags=["document"])

tracer = trace.get_tracer(__name__)

# Upper bound on a proxied document. Meeting agenda/minutes PDFs are well under this;
# the cap stops a stray large upstream file from ballooning memory.
_MAX_BYTES = 50 * 1024 * 1024

_MAX_REDIRECTS = 5

# Only allow inline rendering for safe, non-scriptable document types.
# Anything else (e.g. text/html, image/svg+xml) is forced to attachment + octet-stream
# to prevent Same-Origin XSS.
_SAFE_INLINE_CONTENT_TYPES = frozenset({"application/pdf"})

# Granular timeouts. SuiteOne lazily materializes large (1–5 MB) PDFs server-side, so
# the *read* budget is generous; connect stays short so a dead host fails fast. The old
# flat 20s total timeout tripped on slow generation and surfaced as a 502.
_TIMEOUT = httpx.Timeout(connect=10.0, read=60.0, write=15.0, pool=10.0)
# Behind a VPN some sites never answer the connection; the home line is next, so give up on it sooner (#5927).
_VPN_TIMEOUT = httpx.Timeout(connect=4.0, read=60.0, write=15.0, pool=10.0)

# SuiteOne portals answer the FIRST cold request for an agenda/minutes file with an
# empty 200 (or a stall) while the file is generated, then serve the real bytes on a
# retry. We retry transient failures (timeouts, 5xx) AND empty 200s a few times.
_RETRY_ATTEMPTS = 3
_RETRY_BACKOFF_S = 1.0

# An S3 bucket named with an underscore, addressed by host name: see _redirect_target.
_S3_UNDERSCORE_BUCKET = re.compile(r"([a-z0-9.-]*_[a-z0-9._-]*)\.s3\.amazonaws\.com")

# SSRF allow-list: a URL is proxyable only if it is a document we already serve.
_URL_KNOWN_SQL = """
    SELECT document_url
    FROM event_meeting_document
    WHERE document_url = $1
    LIMIT 1
"""

# Files found through a recording's own description (#5714) are in this table only. Asked second, so the files we already
# serve keep opening on a database that doesn't have the table yet.
_URL_KNOWN_FOR_MEETING_SQL = """
    SELECT document_url
    FROM meeting_official_document
    WHERE document_url = $1
    LIMIT 1
"""


class _BlockedTargetError(Exception):
    """Raised when a target or redirect URL points to a non-public or disallowed host."""


def _is_public_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True only when the IP address is globally routable."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_global
        and not ip.is_multicast
        and not ip.is_private
        and not ip.is_loopback
        and not ip.is_link_local
        and not ip.is_reserved
        and not ip.is_unspecified
    )


async def _validate_public_url(url: str) -> None:
    """Ensure ``url`` is an http(s) URL whose host resolves exclusively to public IPs."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise _BlockedTargetError("Disallowed URL scheme or missing host")

    host = parsed.hostname
    try:
        ip_literal = ipaddress.ip_address(host)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if not _is_public_ip(ip_literal):
            raise _BlockedTargetError(f"Non-public IP address: {host}")
        return

    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, host, None, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as exc:
        raise httpx.ConnectError(f"Failed to resolve host {host}: {exc}") from exc

    if not infos:
        raise _BlockedTargetError(f"Host resolved to no addresses: {host}")

    for info in infos:
        raw_addr = info[4][0].split("%", 1)[0]
        try:
            resolved_ip = ipaddress.ip_address(raw_addr)
        except ValueError as exc:
            raise _BlockedTargetError(f"Invalid resolved IP {raw_addr}") from exc
        if not _is_public_ip(resolved_ip):
            raise _BlockedTargetError(f"Host {host} resolved to non-public IP {raw_addr}")


def _resolve_response_type(upstream_content_type: str | None) -> tuple[str, str]:
    """Return a safe ``(media_type, content_disposition)`` pair for the proxied response."""
    raw_ct = (upstream_content_type or "").split(";")[0].strip().lower()
    if raw_ct in _SAFE_INLINE_CONTENT_TYPES:
        return raw_ct, "inline"
    return "application/octet-stream", "attachment"


def _mounts(url: str) -> dict[str, httpx.AsyncBaseTransport]:
    """How to reach the host of a file archive.org saved (#5880): by its public DNS address, since the lookup behind the
    owner's VPN gives a wrong one (#5812). No other host is touched."""
    if (urlparse(url).hostname or "").lower() != "web.archive.org":
        return {}
    from scrapers.net.public_dns import public_dns_async_transport

    return {"https://web.archive.org": public_dns_async_transport()}


class _HomeLineTransport(httpx.AsyncBaseTransport):
    """One request over the home line, for a machine whose VPN a government's site cuts off (#5927). It reads at most
    one byte more than ``_MAX_BYTES``, so the size check that follows still refuses a file that is too large."""

    def __init__(self, iface: str) -> None:
        self._iface = iface

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return await asyncio.to_thread(self._send, request)

    def _send(self, request: httpx.Request) -> httpx.Response:
        from scrapers.net.direct import direct_transport

        asked = httpx.Request(request.method, request.url, headers=request.headers, extensions=request.extensions)
        with direct_transport(self._iface) as transport:
            resp = transport.handle_request(asked)
            try:
                body = bytearray()
                for chunk in resp.stream:
                    body.extend(chunk)
                    if len(body) > _MAX_BYTES:
                        raise HTTPException(status_code=413, detail="Document too large to display")
            finally:
                resp.close()
        return httpx.Response(resp.status_code, headers=resp.headers, content=bytes(body), request=request)


#: Hosts the VPN couldn't reach that answered over the home line, so the next file from one opens without the wait.
_home_line_hosts: set[str] = set()


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _home_line(url: str) -> _HomeLineTransport | None:
    """The home line for this address, when this machine is behind a VPN; None in production, and for a host that never
    gets it (Google, YouTube) or that has its own way in (archive.org)."""
    try:
        from scrapers.net.direct import direct_interface, is_excluded_host
    except ImportError:  # an API installed without the readers has no VPN to step around
        return None

    if is_excluded_host(url) or _host(url) == "web.archive.org":
        return None
    iface = direct_interface()
    return _HomeLineTransport(iface) if iface else None


def _cut_off(exc: Exception) -> bool:
    """The connection itself failed, so no answer came: not a refusal."""
    from scrapers.net.direct import is_connection_failure

    return is_connection_failure(exc)


def _redirect_target(current_url: str, location: str) -> str:
    """The address a redirect leads to, in a form Python's TLS check can verify (#5715).

    Granicus keeps its agendas and minutes in an S3 bucket with underscores in its name. The certificate's wildcard
    doesn't cover such a host for Python (it does for browsers), so the same file is asked for by its path on
    s3.amazonaws.com, whose certificate is checked as usual. A signed address is left alone: its signature names the host.
    """
    target = urljoin(current_url, location)
    parsed = urlparse(target)
    match = _S3_UNDERSCORE_BUCKET.fullmatch((parsed.hostname or "").lower())
    if parsed.scheme != "https" or not match or "signature=" in parsed.query.lower():
        return target
    return parsed._replace(netloc="s3.amazonaws.com", path=f"/{match.group(1)}{parsed.path}").geturl()


async def _stream_bounded_body(resp: httpx.Response) -> bytes:
    """Stream ``resp`` up to ``_MAX_BYTES``, aborting immediately if exceeded."""
    content_length = resp.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > _MAX_BYTES:
                raise HTTPException(status_code=413, detail="Document too large to display")
        except ValueError:
            pass

    buf = bytearray()
    async for chunk in resp.aiter_bytes():
        buf.extend(chunk)
        if len(buf) > _MAX_BYTES:
            raise HTTPException(status_code=413, detail="Document too large to display")
    return bytes(buf)


async def fetch_public_document(
    url: str, *, headers: dict[str, str], timeout: httpx.Timeout | float = _TIMEOUT
) -> tuple[int, bytes, str | None]:
    """GET ``url`` following at most ``_MAX_REDIRECTS`` redirects by hand, checking EVERY hop with
    ``_validate_public_url`` (#2144). Returns ``(status, body, content_type)``; the body is bounded by ``_MAX_BYTES``.
    Raises ``_BlockedTargetError`` for a non-public target and ``HTTPException(502)`` for too many redirects."""
    current_url = url
    async with httpx.AsyncClient(follow_redirects=False, timeout=timeout, headers=headers, mounts=_mounts(url)) as client:
        for _ in range(_MAX_REDIRECTS + 1):
            await _validate_public_url(current_url)
            async with client.stream("GET", current_url, follow_redirects=False) as resp:
                if resp.is_redirect:
                    location = resp.headers.get("location")
                    if not location:
                        return resp.status_code, b"", None
                    current_url = _redirect_target(current_url, location)
                    continue
                if resp.status_code != 200:
                    return resp.status_code, b"", None
                return 200, await _stream_bounded_body(resp), resp.headers.get("content-type")
    raise HTTPException(status_code=502, detail="Too many redirects")


@router.get("/proxy")
async def proxy_document(
    url: str = Query(..., description="Document URL to proxy (must be a known meeting document)"),
):
    """Stream a known meeting document through the API for same-origin rendering."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        known = await conn.fetchval(_URL_KNOWN_SQL, url)
        if not known:
            try:
                known = await conn.fetchval(_URL_KNOWN_FOR_MEETING_SQL, url)
            except asyncpg.exceptions.UndefinedTableError:
                known = None
    if not known:
        # Not a document we serve — refuse rather than fetch an arbitrary URL.
        raise HTTPException(status_code=404, detail="Unknown document")
    # Fetch the URL as stored, never the request's string (#2144, CodeQL #22).
    url = str(known)

    with tracer.start_as_current_span("document.proxy") as span:
        span.set_attribute("document.url", url)

        content: bytes | None = None
        upstream_content_type: str | None = None
        last_status: int | None = None
        last_error: Exception | None = None
        headers = {"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"}

        home = _home_line(url)
        on_home_line = home is not None and _host(url) in _home_line_hosts
        async with (
            httpx.AsyncClient(
                follow_redirects=False, timeout=_VPN_TIMEOUT if home else _TIMEOUT, headers=headers, mounts=_mounts(url)
            ) as usual,
            httpx.AsyncClient(follow_redirects=False, timeout=_TIMEOUT, headers=headers, transport=home) as over_home,
        ):
            for attempt in range(_RETRY_ATTEMPTS):
                client = over_home if on_home_line else usual
                current_url = url
                content = None
                last_status = None
                try:
                    for _ in range(_MAX_REDIRECTS + 1):
                        await _validate_public_url(current_url)
                        async with client.stream(
                            "GET", current_url, follow_redirects=False
                        ) as resp:
                            if resp.is_redirect:
                                location = resp.headers.get("location")
                                if not location:
                                    last_status = resp.status_code
                                    break
                                current_url = _redirect_target(current_url, location)
                                continue

                            last_status = resp.status_code
                            if resp.status_code != 200:
                                logger.warning(
                                    "Document proxy got {} for {} (attempt {}/{})",
                                    resp.status_code, current_url, attempt + 1, _RETRY_ATTEMPTS,
                                )
                                break

                            body = await _stream_bounded_body(resp)
                            if not body:
                                logger.warning(
                                    "Document proxy got 200 (0 bytes) for {} (attempt {}/{})",
                                    current_url, attempt + 1, _RETRY_ATTEMPTS,
                                )
                                content = b""
                                break

                            content = body
                            upstream_content_type = resp.headers.get("content-type")
                            break
                    else:
                        raise HTTPException(status_code=502, detail="Too many redirects")
                except _BlockedTargetError as exc:
                    span.set_attribute("upstream.blocked", True)
                    logger.warning("Document proxy blocked target {}: {}", current_url, exc)
                    raise HTTPException(status_code=403, detail="Document URL target is not allowed") from exc
                except httpx.HTTPError as exc:
                    last_error = exc
                    logger.warning(
                        "Document proxy fetch failed for {} (attempt {}/{}): {}",
                        url, attempt + 1, _RETRY_ATTEMPTS, exc,
                    )
                    if home and _cut_off(exc):
                        if on_home_line:
                            _home_line_hosts.discard(_host(url))
                            break  # neither line reaches it
                        on_home_line = True  # at once: the site cut the VPN off (#5927)
                        continue
                else:
                    if last_status == 403 and home and not on_home_line:
                        on_home_line = True  # one try over the home line (#2555); a 403 there is final
                        continue
                    if content and on_home_line:
                        _home_line_hosts.add(_host(url))
                    # The source has answered: it doesn't have the file, or won't give it. Asking again only makes the
                    # reader wait (#5715), and a 403 or 429 means stop.
                    if content or (last_status is not None and 400 <= last_status < 500):
                        break

                if attempt < _RETRY_ATTEMPTS - 1:
                    await asyncio.sleep(_RETRY_BACKOFF_S * (attempt + 1))

        if content is None and last_status is None:
            # Every attempt raised (timeout / connection error).
            span.set_attribute("upstream.error", str(last_error))
            raise HTTPException(status_code=502, detail="Failed to fetch document") from last_error

        if last_status is not None and last_status != 200:
            span.set_attribute("upstream.status", last_status)
            raise HTTPException(status_code=502, detail=f"Upstream returned {last_status}")

        if not content:
            # 200 but no bytes after retries — the source portal no longer holds this
            # file (common for purged older-meeting agendas). Signal "gone", not a 502,
            # so the viewer shows an "open the original" state instead of an error.
            span.set_attribute("upstream.empty", True)
            logger.info("Document proxy: upstream served an empty document for {}", url)
            raise HTTPException(status_code=404, detail="Document not available from source")

        content_type, disposition = _resolve_response_type(upstream_content_type)
        span.set_attribute("document.content_type", content_type)

    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Cache-Control": "public, max-age=3600",
            "Content-Disposition": disposition,
            "X-Content-Type-Options": "nosniff",
        },
    )
