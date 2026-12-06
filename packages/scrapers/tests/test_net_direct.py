"""scrapers.net.direct: route parsing and which failures trigger the retry (#2014). No network."""

from __future__ import annotations

import httpx
import pytest
from scrapers.net import direct

HEADER = "Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\tMTU\tWindow\tIRTT\n"


def _row(iface, dest, mask, metric=0):
    return f"{iface}\t{dest}\t0101A8C0\t0003\t0\t0\t{metric}\t{mask}\t0\t0\t0\n"


VPN = HEADER + _row("eth2", "00000000", "00000000", 0) + _row("eth3", "00000000", "00000080", 0) + _row(
    "eth3", "00000080", "00000080", 0
)
NO_VPN = HEADER + _row("eth2", "00000000", "00000000", 0) + _row("eth2", "0001A8C0", "00FFFFFF", 0)


def test_vpn_present_returns_default_device():
    assert direct.parse_direct_interface(VPN) == "eth2"


def test_no_vpn_returns_none():
    assert direct.parse_direct_interface(NO_VPN) is None


def test_env_override_and_off(monkeypatch):
    monkeypatch.setenv("OPEN_NAVIGATOR_DIRECT_IFACE", "wlan9")
    assert direct.direct_interface() == "wlan9"
    monkeypatch.setenv("OPEN_NAVIGATOR_DIRECT_FALLBACK", "0")
    assert direct.direct_interface() is None


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": "open-navigator"})


@pytest.fixture
def fake_direct(monkeypatch):
    calls = []

    class Fake:
        def get(self, url, **kw):
            calls.append((url, kw))
            return httpx.Response(200, text="ok")

    monkeypatch.setattr(direct, "direct_interface", lambda: "eth2")
    monkeypatch.setattr(direct, "_direct_client", lambda *a, **k: Fake())
    direct._logged_hosts.clear()
    return calls


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectError("[SSL: UNEXPECTED_EOF_WHILE_READING] eof"),
        httpx.ConnectTimeout("timed out"),
        httpx.ReadError("Connection reset by peer"),
        httpx.RemoteProtocolError("Server disconnected"),
    ],
)
def test_retry_fires_on_connection_failures(fake_direct, exc):
    def handler(request):
        raise exc

    resp = direct.get_with_direct_fallback(_client(handler), "https://x.gov/a")
    assert resp.status_code == 200
    assert fake_direct[0][1]["headers"]["user-agent"] == "open-navigator"


@pytest.mark.parametrize("status", [403, 429, 404, 500])
def test_no_retry_on_http_status(fake_direct, status):
    resp = direct.get_with_direct_fallback(_client(lambda r: httpx.Response(status)), "https://x.gov/a")
    assert resp.status_code == status
    assert fake_direct == []


def test_no_interface_reraises_original(monkeypatch):
    monkeypatch.setattr(direct, "direct_interface", lambda: None)

    def handler(request):
        raise httpx.ConnectError("eof")

    with pytest.raises(httpx.ConnectError, match="eof"):
        direct.get_with_direct_fallback(_client(handler), "https://x.gov/a")


def test_async_variant_retries(fake_direct):
    import asyncio

    asyncio.run(_async_case())


async def _async_case():
    def handler(request):
        raise httpx.ConnectTimeout("t")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        resp = await direct.aget_with_direct_fallback(c, "https://x.gov/a")
    assert resp.status_code == 200
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(429))) as c:
        assert (await direct.aget_with_direct_fallback(c, "https://x.gov/a")).status_code == 429


def test_google_and_youtube_hosts_never_get_the_direct_retry() -> None:
    from scrapers.net import direct

    for url in ("https://www.youtube.com/watch?v=x", "https://youtu.be/x", "https://i.ytimg.com/a.jpg",
                "https://www.googleapis.com/youtube/v3/videos", "https://docs.google.com/x",
                "https://rr1---sn.googlevideo.com/v",
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent",
                "https://us-central1-aiplatform.googleapis.com/v1/x", "https://ai.google.dev/gemini-api",
                "https://gemini.google.com/app", "https://aistudio.google.com/"):
        assert direct.is_excluded_host(url), url
    for url in ("https://elliscountytx.gov/AgendaCenter", "https://tuscaloosaal.api.civicclerk.com/v1/Events",
                "https://notgoogle.com.example.org/"):
        assert not direct.is_excluded_host(url), url


def test_excluded_host_reraises_the_original_error(monkeypatch) -> None:
    import httpx
    import pytest
    from scrapers.net import direct

    monkeypatch.setattr(direct, "direct_interface", lambda: "eth2")
    err = httpx.ConnectError("[SSL: UNEXPECTED_EOF_WHILE_READING]")

    def boom(request):
        raise err

    client = httpx.Client(transport=httpx.MockTransport(boom))
    with pytest.raises(httpx.ConnectError):
        direct.get_with_direct_fallback(client, "https://www.youtube.com/watch?v=x")
