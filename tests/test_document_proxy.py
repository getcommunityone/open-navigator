"""Offline tests for /api/document/proxy SSRF, streaming size, and XSS guards."""
from __future__ import annotations

import socket
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI

from api.routes import documents

_REAL_ASYNC_CLIENT = httpx.AsyncClient
_REAL_HOME_LINE = documents._home_line


@asynccontextmanager
async def _asgi_client(app: FastAPI):
    async with _REAL_ASYNC_CLIENT(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        yield client


class _FakeConn:
    def __init__(self, known: bool) -> None:
        self._known = known

    async def fetchval(self, _sql: str, url: str):
        # The route fetches the URL as stored (#2144), so the fake returns the stored URL.
        return url if self._known else None


class _FakePool:
    def __init__(self, known: bool) -> None:
        self._known = known

    @asynccontextmanager
    async def acquire(self):
        yield _FakeConn(self._known)


def _make_app() -> FastAPI:
    app = FastAPI()
    app.include_router(documents.router, prefix="/api")
    return app


def _patch_dns(monkeypatch, mapping: dict[str, list[str]]) -> None:
    def _fake_getaddrinfo(host: str, port, **_kwargs):
        if host not in mapping:
            raise socket.gaierror(f"Unmocked host: {host}")
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))
            for ip in mapping[host]
        ]

    monkeypatch.setattr(documents.socket, "getaddrinfo", _fake_getaddrinfo)


def _patch_httpx(monkeypatch, handler) -> list[str]:
    requested_urls: list[str] = []
    transport = httpx.MockTransport(
        lambda req: (requested_urls.append(str(req.url)) or handler(req))
    )
    real_async_client = httpx.AsyncClient

    def _client_factory(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(documents.httpx, "AsyncClient", _client_factory)
    return requested_urls


@pytest.fixture(autouse=True)
def _no_retry_sleep(monkeypatch):
    async def _fast_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(documents.asyncio, "sleep", _fast_sleep)


@pytest.fixture(autouse=True)
def _no_vpn_here(monkeypatch):
    """The machine running the tests may be behind a VPN; only the home-line tests below say so."""
    monkeypatch.setattr(documents, "_home_line", lambda _url: None)


@pytest.mark.asyncio
async def test_unknown_document_returns_404(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=False)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://example.gov/unknown.pdf"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_valid_pdf_served_inline_with_nosniff(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    _patch_httpx(
        monkeypatch,
        lambda _req: httpx.Response(
            200,
            content=b"%PDF-1.4\nhello",
            headers={"Content-Type": "application/pdf; charset=utf-8"},
        ),
    )

    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/agenda.pdf"})
    assert resp.status_code == 200
    assert resp.content == b"%PDF-1.4\nhello"
    assert resp.headers["content-type"].startswith("application/pdf")
    assert resp.headers["content-disposition"] == "inline"
    assert resp.headers["x-content-type-options"] == "nosniff"


@pytest.mark.asyncio
@pytest.mark.parametrize("upstream_ct", ["text/html", "image/svg+xml", "application/xhtml+xml"])
async def test_unsafe_content_type_forced_to_attachment(monkeypatch, upstream_ct: str):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    _patch_httpx(
        monkeypatch,
        lambda _req: httpx.Response(
            200,
            content=b"<script>alert(1)</script>",
            headers={"Content-Type": upstream_ct},
        ),
    )

    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/page.html"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/octet-stream"
    assert resp.headers["content-disposition"] == "attachment"
    assert resp.headers["x-content-type-options"] == "nosniff"


@pytest.mark.asyncio
async def test_oversized_content_length_returns_413_without_retry(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    requested = _patch_httpx(
        monkeypatch,
        lambda _req: httpx.Response(
            200,
            content=b"small",
            headers={
                "Content-Type": "application/pdf",
                "Content-Length": str(documents._MAX_BYTES + 1),
            },
        ),
    )

    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/huge.pdf"})
    assert resp.status_code == 413
    assert len(requested) == 1


@pytest.mark.asyncio
async def test_oversized_stream_aborts_with_413(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    monkeypatch.setattr(documents, "_MAX_BYTES", 1024)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})

    class _ChunkedStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            for _ in range(10):
                yield b"x" * 256

    requested = _patch_httpx(
        monkeypatch,
        lambda _req: httpx.Response(
            200,
            stream=_ChunkedStream(),
            headers={"Content-Type": "application/pdf"},
        ),
    )

    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/stream.pdf"})
    assert resp.status_code == 413
    assert len(requested) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "redirect_target",
    [
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://internal.corp/secret.pdf",
        "file:///etc/passwd",
    ],
)
async def test_redirect_to_private_or_disallowed_target_blocked(monkeypatch, redirect_target: str):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(
        monkeypatch,
        {
            "portal.example.gov": ["93.184.216.34"],
            "internal.corp": ["10.0.0.5"],
        },
    )
    requested = _patch_httpx(
        monkeypatch,
        lambda _req: httpx.Response(302, headers={"Location": redirect_target}),
    )

    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/redir.pdf"})
    assert resp.status_code == 403
    assert requested == ["https://portal.example.gov/redir.pdf"]


@pytest.mark.asyncio
async def test_redirect_to_public_host_succeeds(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(
        monkeypatch,
        {
            "portal.example.gov": ["93.184.216.34"],
            "cdn.example.gov": ["93.184.216.35"],
        },
    )

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "portal.example.gov":
            return httpx.Response(302, headers={"Location": "https://cdn.example.gov/final.pdf"})
        return httpx.Response(
            200,
            content=b"%PDF-1.7\nok",
            headers={"Content-Type": "application/pdf"},
        )

    _patch_httpx(monkeypatch, _handler)
    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/redir.pdf"})
    assert resp.status_code == 200
    assert resp.content == b"%PDF-1.7\nok"


@pytest.mark.asyncio
async def test_too_many_redirects_returns_502(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    _patch_httpx(
        monkeypatch,
        lambda _req: httpx.Response(302, headers={"Location": "https://portal.example.gov/loop"}),
    )

    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/loop"})
    assert resp.status_code == 502


@pytest.mark.asyncio
async def test_empty_200_retries_then_succeeds(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    calls = {"n": 0}

    def _handler(_req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(200, content=b"", headers={"Content-Type": "application/pdf"})
        return httpx.Response(200, content=b"%PDF-1.4\nwarmed", headers={"Content-Type": "application/pdf"})

    _patch_httpx(monkeypatch, _handler)
    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/cold.pdf"})
    assert resp.status_code == 200
    assert resp.content == b"%PDF-1.4\nwarmed"
    assert calls["n"] == 2


# --- the shared helper the meeting-comparison gap analysis uses (#2144, CodeQL #23) ----------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("redirect_target", ["http://127.0.0.1/admin", "http://169.254.169.254/latest/meta-data/"])
async def test_fetch_public_document_refuses_inward_redirect(monkeypatch, redirect_target: str):
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    requested = _patch_httpx(monkeypatch, lambda _req: httpx.Response(302, headers={"Location": redirect_target}))
    with pytest.raises(documents._BlockedTargetError):
        await documents.fetch_public_document("https://portal.example.gov/a.pdf", headers={})
    assert requested == ["https://portal.example.gov/a.pdf"]


@pytest.mark.asyncio
async def test_fetch_public_document_follows_public_redirect(monkeypatch):
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"], "cdn.example.gov": ["93.184.216.35"]})

    def handler(req):
        if req.url.host == "portal.example.gov":
            return httpx.Response(302, headers={"Location": "https://cdn.example.gov/a.pdf"})
        return httpx.Response(200, content=b"%PDF-1.4", headers={"content-type": "application/pdf"})

    _patch_httpx(monkeypatch, handler)
    status, body, ctype = await documents.fetch_public_document("https://portal.example.gov/a.pdf", headers={})
    assert (status, body, ctype) == (200, b"%PDF-1.4", "application/pdf")


GRANICUS = "https://comstock-mi.granicus.com/AgendaViewer.php?view_id=2&clip_id=235"
BUCKET = "granicus_production_attachments"


@pytest.mark.asyncio
async def test_granicus_file_is_fetched_by_path_so_its_certificate_can_be_checked(monkeypatch):
    """#5715: a bucket name with underscores fails Python's TLS check as a host name."""
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"comstock-mi.granicus.com": ["93.184.216.34"], "s3.amazonaws.com": ["52.216.0.1"]})

    def _handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "comstock-mi.granicus.com":
            return httpx.Response(302, headers={"Location": f"https://{BUCKET}.s3.amazonaws.com/comstock-mi/7f54.pdf"})
        return httpx.Response(200, content=b"%PDF-1.4", headers={"Content-Type": "application/pdf"})

    requested = _patch_httpx(monkeypatch, _handler)
    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": GRANICUS})
    assert resp.status_code == 200
    assert requested[-1] == f"https://s3.amazonaws.com/{BUCKET}/comstock-mi/7f54.pdf"
    status, body, _ = await documents.fetch_public_document(GRANICUS, headers={})
    assert (status, body) == (200, b"%PDF-1.4")


@pytest.mark.asyncio
async def test_rewritten_address_is_still_checked(monkeypatch):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"comstock-mi.granicus.com": ["93.184.216.34"], "s3.amazonaws.com": ["10.0.0.7"]})
    requested = _patch_httpx(
        monkeypatch, lambda _req: httpx.Response(302, headers={"Location": f"https://{BUCKET}.s3.amazonaws.com/a.pdf"})
    )
    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": GRANICUS})
    assert resp.status_code == 403
    assert requested == [GRANICUS]


@pytest.mark.parametrize(
    "location",
    [
        "https://my-bucket.s3.amazonaws.com/a.pdf",  # no underscore: the certificate covers it
        f"http://{BUCKET}.s3.amazonaws.com/a.pdf",
        f"https://{BUCKET}.s3.amazonaws.com/a.pdf?X-Amz-Signature=abc",  # the signature names the host
        f"https://{BUCKET}.s3.amazonaws.com.example.org/a.pdf",
        "https://a_b.example.org/a.pdf",
    ],
)
def test_other_redirects_are_followed_as_given(location: str):
    assert documents._redirect_target(GRANICUS, location) == location


@pytest.mark.asyncio
@pytest.mark.parametrize(("status", "asked"), [(404, 1), (403, 1), (429, 1), (503, 3)])
async def test_a_refusal_is_not_asked_again(monkeypatch, status: int, asked: int):
    async def _fake_pool():
        return _FakePool(known=True)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    requested = _patch_httpx(monkeypatch, lambda _req: httpx.Response(status))
    async with _asgi_client(_make_app()) as client:
        resp = await client.get("/api/document/proxy", params={"url": "https://portal.example.gov/agenda.pdf"})
    assert resp.status_code == 502
    assert len(requested) == asked


def test_only_archive_org_is_reached_by_its_public_address():
    """#5880: the owner's VPN gives a wrong address for web.archive.org; every other host keeps the ordinary lookup."""
    pytest.importorskip("scrapers")
    saved = "https://web.archive.org/web/20260101000000if_/https://x.gov/a.pdf"
    assert list(documents._mounts(saved)) == ["https://web.archive.org"]
    for url in ("https://x.gov/a.pdf", "https://web.archive.org.example.com/a.pdf"):
        assert documents._mounts(url) == {}


# --- the home line, for a machine behind a VPN (#5927) ---

PDF = "https://portal.example.gov/agenda.pdf"


class _FakeHomeLine(httpx.AsyncBaseTransport):
    def __init__(self, answer) -> None:
        self.answer, self.asked = answer, []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.asked.append((str(request.url), request.headers["user-agent"]))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


async def _open_over(monkeypatch, vpn, home, times: int = 1):
    """The proxy's last answer, and what each line was asked, with the two lines' answers given."""
    async def _fake_pool():
        return _FakePool(known=True)

    asked: list[str] = []

    def _over_vpn(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        if isinstance(vpn, Exception):
            raise vpn
        return httpx.Response(vpn)

    def _client_factory(*args, **kwargs):
        if kwargs.get("transport") is None:
            kwargs["transport"] = httpx.MockTransport(_over_vpn)
        return _REAL_ASYNC_CLIENT(*args, **kwargs)

    monkeypatch.setattr(documents, "get_db_pool", _fake_pool)
    monkeypatch.setattr(documents, "_home_line_hosts", set())
    monkeypatch.setattr(documents, "_home_line", lambda _url: home)
    monkeypatch.setattr(documents.httpx, "AsyncClient", _client_factory)
    _patch_dns(monkeypatch, {"portal.example.gov": ["93.184.216.34"]})
    async with _asgi_client(_make_app()) as client:
        for _ in range(times):
            resp = await client.get("/api/document/proxy", params={"url": PDF})
    return resp, asked


def _pdf() -> httpx.Response:
    return httpx.Response(200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"})


@pytest.mark.asyncio
@pytest.mark.parametrize("vpn", [httpx.ConnectError("cut off"), 403])
async def test_a_site_that_cuts_the_vpn_off_is_asked_once_over_the_home_line(monkeypatch, vpn):
    pytest.importorskip("scrapers")
    home = _FakeHomeLine(_pdf())
    resp, asked = await _open_over(monkeypatch, vpn, home)
    assert (resp.status_code, resp.content) == (200, b"%PDF-1.7")
    assert asked == [PDF]
    assert home.asked == [(PDF, documents.USER_AGENT)]


@pytest.mark.asyncio
async def test_the_next_file_from_that_site_goes_straight_to_the_home_line(monkeypatch):
    pytest.importorskip("scrapers")
    home = _FakeHomeLine(_pdf())
    resp, asked = await _open_over(monkeypatch, httpx.ConnectError("cut off"), home, times=2)
    assert resp.status_code == 200
    assert (len(asked), len(home.asked)) == (1, 2)


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", [httpx.Response(403), httpx.Response(429), httpx.ConnectError("down")])
async def test_a_refusal_over_the_home_line_is_final(monkeypatch, answer):
    pytest.importorskip("scrapers")
    home = _FakeHomeLine(answer)
    resp, asked = await _open_over(monkeypatch, 403, home)
    assert resp.status_code == 502
    assert (len(asked), len(home.asked)) == (1, 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("vpn", [404, 429])
async def test_another_answer_never_reaches_the_home_line(monkeypatch, vpn):
    home = _FakeHomeLine(_pdf())
    resp, asked = await _open_over(monkeypatch, vpn, home)
    assert (resp.status_code, len(asked), home.asked) == (502, 1, [])


def test_which_sites_get_a_home_line(monkeypatch):
    direct = pytest.importorskip("scrapers.net.direct")
    monkeypatch.setattr(direct, "direct_interface", lambda: "eth9")
    assert _REAL_HOME_LINE(PDF) is not None
    for url in ("https://drive.google.com/a.pdf", "https://web.archive.org/web/20260101000000if_/https://x.gov/a.pdf"):
        assert _REAL_HOME_LINE(url) is None
    monkeypatch.setattr(direct, "direct_interface", lambda: None)  # no VPN: production
    assert _REAL_HOME_LINE(PDF) is None


@pytest.mark.asyncio
async def test_the_home_line_keeps_the_size_limit(monkeypatch):
    direct = pytest.importorskip("scrapers.net.direct")
    monkeypatch.setattr(documents, "_MAX_BYTES", 4)
    monkeypatch.setattr(direct, "direct_transport", lambda _iface: httpx.MockTransport(lambda _r: httpx.Response(200, content=b"12345")))
    with pytest.raises(documents.HTTPException) as stopped:
        await documents._HomeLineTransport("eth9").handle_async_request(httpx.Request("GET", PDF))
    assert stopped.value.status_code == 413
