"""archive.org is reached at its public DNS address (#5812): no network."""

from __future__ import annotations

import httpx
import pytest
from scrapers.net import public_dns as p


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(p, "_known", {})


def test_it_uses_the_public_answer_and_asks_once(monkeypatch):
    asked = []
    monkeypatch.setattr(p, "_ask", lambda resolver, host: asked.append(host) or "192.0.2.7")
    assert p.connect_address("web.archive.org", 443) == ("192.0.2.7", 443)
    assert p.public_address("WEB.archive.org.") == "192.0.2.7"
    assert asked == ["web.archive.org"]


def test_a_second_resolver_then_the_machines_own_lookup(monkeypatch):
    asked = []

    def down(resolver, host):
        asked.append(resolver)
        raise httpx.ConnectError("down")

    monkeypatch.setattr(p, "_ask", down)
    monkeypatch.setattr(p.socket, "getaddrinfo", lambda *a: [(0, 0, 0, "", ("198.51.100.1", 443))])
    assert p.connect_address("web.archive.org", 443) == ("198.51.100.1", 443)
    assert asked == list(p.RESOLVERS)


@pytest.mark.parametrize("host", ["notarchive.org", "example.gov", "archive.org.example.com"])
def test_other_hosts_are_never_asked_about(monkeypatch, host):
    monkeypatch.setattr(p, "_ask", lambda *a: pytest.fail("asked"))
    assert p.public_address(host) is None


def test_an_answer_that_is_not_an_address_is_not_used(monkeypatch):
    reply = {"Answer": [{"type": 5, "data": "alias.example."}, {"type": 1, "data": "not an address"}]}
    monkeypatch.setattr(p.httpx, "get", lambda url, **kw: httpx.Response(200, json=reply, request=httpx.Request("GET", url)))
    assert p.public_address("web.archive.org") is None


def test_the_transport_connects_to_that_address_and_keeps_the_name(monkeypatch):
    from httpcore._backends.sync import SyncBackend

    monkeypatch.setattr(p, "_ask", lambda *a: "192.0.2.7")
    seen = []

    def connect(self, host, port, *a, **kw):
        seen.append((host, port))
        raise OSError("stop here")

    monkeypatch.setattr(SyncBackend, "connect_tcp", connect)
    with httpx.Client(transport=p.public_dns_transport()) as client, pytest.raises(OSError):
        client.get("https://web.archive.org/")
    assert seen == [("192.0.2.7", 443)]


@pytest.mark.asyncio
async def test_the_async_transport_does_the_same(monkeypatch):
    from httpcore._backends.auto import AutoBackend

    monkeypatch.setattr(p, "_ask", lambda *a: "192.0.2.7")
    seen = []

    async def connect(self, host, port, *a, **kw):
        seen.append((host, port))
        raise OSError("stop here")

    monkeypatch.setattr(AutoBackend, "connect_tcp", connect)
    async with httpx.AsyncClient(transport=p.public_dns_async_transport()) as client:
        with pytest.raises(OSError):
            await client.get("https://web.archive.org/")
    assert seen == [("192.0.2.7", 443)]
