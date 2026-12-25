"""#5172: look up guessed channel handles through channels.list?forHandle (1 unit) before any search."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from scrapers.youtube import youtube_channel_discovery as ycd


class _FakeKeyPool:
    def __init__(self, key: str | None = "fake-key") -> None:
        self._key = key

    @property
    def has_keys(self) -> bool:
        return True

    def current(self) -> str | None:
        return self._key

    def note_skipped(self, what: str) -> None:
        return None


class _FakeProver:
    def __init__(self, accept: bool, reason: str = "website_match") -> None:
        self._accept = accept
        self._reason = reason
        self.calls: list[dict[str, Any]] = []

    def check(self, channel_id: str, **kwargs: Any) -> tuple[bool, str, None]:
        self.calls.append({"channel_id": channel_id, **kwargs})
        return self._accept, self._reason, None


def _make_discovery(key: str | None = "fake-key") -> ycd.YouTubeChannelDiscovery:
    d = ycd.YouTubeChannelDiscovery.__new__(ycd.YouTubeChannelDiscovery)
    d.api_key = "YOUTUBE_API_KEY"
    d.key_pool = _FakeKeyPool(key)  # type: ignore[assignment]
    d.api_calls_skipped = 0
    return d


def _channel_item(channel_id: str, title: str, custom_url: str) -> dict[str, Any]:
    return {
        "items": [
            {
                "id": channel_id,
                "snippet": {"title": title, "customUrl": custom_url},
                "statistics": {"videoCount": "42", "subscriberCount": "100", "viewCount": "5000"},
            }
        ]
    }


def test_right_handle_accepted_without_website(monkeypatch: pytest.MonkeyPatch) -> None:
    d = _make_discovery()
    calls: list[tuple[str, dict[str, Any]]] = []

    async def fake_get(endpoint: str, params: dict[str, Any], what: str) -> dict[str, Any]:
        calls.append((endpoint, params))
        return _channel_item("UC123", "City of Irvine", "@cityofirvine")

    monkeypatch.setattr(d, "_youtube_api_get", fake_get)
    prover = _FakeProver(accept=True)
    out = asyncio.run(d.lookup_handles_via_api("Irvine", "CA", website_url="", page_prover=prover))

    assert len(out) == 1
    assert out[0]["discovery_method"] == "handle_lookup"
    assert out[0]["channel_id"] == "UC123"
    assert calls[0][0] == "channels"
    assert "forHandle" in calls[0][1]
    assert len(calls) == 1  # stops on first proven hit
    assert len(prover.calls) == 1


def test_namesake_handle_refused_by_page_prover(monkeypatch: pytest.MonkeyPatch) -> None:
    d = _make_discovery()

    async def fake_get(endpoint: str, params: dict[str, Any], what: str) -> dict[str, Any]:
        return _channel_item("UC999", "Georgetown", "@cityofgeorgetown")

    monkeypatch.setattr(d, "_youtube_api_get", fake_get)
    prover = _FakeProver(accept=False, reason="nothing_ties_it_to_the_state_or_website")
    out = asyncio.run(d.lookup_handles_via_api("Georgetown", "KY", page_prover=prover))

    assert out == []
    assert len(prover.calls) >= 1


def test_no_handle_found_returns_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    d = _make_discovery()

    async def fake_get(endpoint: str, params: dict[str, Any], what: str) -> dict[str, Any]:
        return {"items": []}

    monkeypatch.setattr(d, "_youtube_api_get", fake_get)
    out = asyncio.run(d.lookup_handles_via_api("NoSuchTown", "WY"))
    assert out == []


def test_spent_key_stops_early_and_leaves_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    d = _make_discovery(key=None)
    calls = 0

    async def fake_get(endpoint: str, params: dict[str, Any], what: str) -> None:
        nonlocal calls
        calls += 1
        d.api_calls_skipped += 1

    monkeypatch.setattr(d, "_youtube_api_get", fake_get)
    out = asyncio.run(d.lookup_handles_via_api("Irvine", "CA"))

    assert out == []
    assert calls == 1
    assert d.api_calls_skipped == 1
