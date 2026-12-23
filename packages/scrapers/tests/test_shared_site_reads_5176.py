"""#5176: one website pool across states, still one read per host, and a dead address service skipped after one wait."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Self

import httpx
import pytest
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube import vpn_refresh
from scrapers.youtube.discover_speed import SharedSiteReads


class _Reader:
    """Counts reads in flight, in all and per host."""

    def __init__(self, seconds: float = 0.02) -> None:
        self.seconds, self.now, self.most, self.most_per_host = seconds, 0, 0, 0
        self.hosts: dict[str, int] = {}
        self.reads: list[str] = []

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_a: object) -> None:
        return None

    async def read_site(self, url: str) -> str:
        host = url.split("/")[2]
        self.reads.append(url)
        self.now += 1
        self.hosts[host] = self.hosts.get(host, 0) + 1
        self.most = max(self.most, self.now)
        self.most_per_host = max(self.most_per_host, self.hosts[host])
        await asyncio.sleep(self.seconds)
        self.now -= 1
        self.hosts[host] -= 1
        if "broken" in url:
            raise RuntimeError("read failed")
        return f"read {url}"


def _reads(n: int, host: str = "") -> list[tuple[str, str]]:
    return [(f"k{i}", f"https://{host or f'town{i}.gov'}/{i}") for i in range(n)]


def test_the_pool_stays_full_across_separate_event_loops() -> None:
    reader, reads = _Reader(), _reads(40)
    shared: SharedSiteReads[str] = SharedSiteReads(lambda: reader, size=8)
    try:
        shared.queue(reads)
        # Each state runs in its own asyncio.run, as discover_one_state does.
        for start in range(0, 40, 4):

            async def state(batch: list[tuple[str, str]]) -> list[str]:
                return [await shared.get(k, u) for k, u in batch]

            assert asyncio.run(state(reads[start : start + 4])) == [f"read {u}" for _, u in reads[start : start + 4]]
    finally:
        shared.close()
    assert reader.most == 8  # not 4, the size of one state
    assert len(reader.reads) == 40  # nothing read twice
    assert not shared._thread.is_alive()


def test_one_request_at_a_time_per_host() -> None:
    reader, reads = _Reader(0.005), _reads(10, host="portal.gov")
    shared: SharedSiteReads[str] = SharedSiteReads(lambda: reader, size=8)
    try:
        shared.queue(reads)

        async def all_of_them() -> None:
            for k, u in reads:
                await shared.get(k, u)

        asyncio.run(all_of_them())
    finally:
        shared.close()
    assert reader.most_per_host == 1


def test_a_failed_read_reaches_the_caller_and_the_rest_go_on() -> None:
    reader = _Reader()
    shared: SharedSiteReads[str] = SharedSiteReads(lambda: reader, size=2)
    try:
        shared.queue([("bad", "https://broken.gov/x"), ("good", "https://good.gov/x")])
        with pytest.raises(RuntimeError, match="read failed"):
            asyncio.run(shared.get("bad", "https://broken.gov/x"))
        assert asyncio.run(shared.get("good", "https://good.gov/x")) == "read https://good.gov/x"
    finally:
        shared.close()


def test_a_slow_website_holds_up_only_its_own_place(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mod, "ARRIVALS_AT_ONCE", 1)

    class Uneven(_Reader):
        async def read_site(self, url: str) -> str:
            await asyncio.sleep(1.5 if "slow" in url else 0.01)
            return url

    def row(jid: str, url: str) -> dict[str, Any]:
        return {
            "jurisdiction_id": jid, "geoid": jid, "entity": "cities", "website_url": url, "population": 1,
            "scraped_youtube_channels": [], "site_checked_at": None,
        }

    rows_of = {
        0: [row("slow", "https://slow.gov"), row("a", "https://a.gov")],
        1: [row("none", ""), row("b", "https://b.gov")],
    }
    shared: SharedSiteReads[str] = SharedSiteReads(Uneven, size=4)
    try:
        shared.queue([(mod.row_key(r), r["website_url"]) for n in rows_of for r in rows_of[n] if r["website_url"]])
        order: list[str] = []
        for _n, rows in mod.as_websites_arrive(rows_of, shared, 60):
            for r in rows:
                if r["website_url"]:
                    assert asyncio.run(shared.get(mod.row_key(r), r["website_url"])) == r["website_url"]
                order.append(r["jurisdiction_id"])
    finally:
        shared.close()
    assert order[0] == "none" and order[-1] == "slow"
    assert sorted(order) == ["a", "b", "none", "slow"]


def test_closing_early_cancels_the_reads_ahead() -> None:
    reader = _Reader(30)
    shared: SharedSiteReads[str] = SharedSiteReads(lambda: reader, size=2)
    shared.queue(_reads(20))
    started = time.monotonic()
    shared.close()
    assert time.monotonic() - started < 5
    assert not shared._thread.is_alive()


def test_only_places_whose_website_is_due_are_read_ahead() -> None:
    def row(jid: str, url: str, channels: list[Any] | None = None) -> dict[str, Any]:
        return {
            "jurisdiction_id": jid, "geoid": jid, "entity": "cities", "website_url": url,
            "scraped_youtube_channels": channels or [], "site_checked_at": None,
        }

    assert mod.pool_reads_site(row("a", "https://a.gov"), 60)
    assert not mod.pool_reads_site(row("b", ""), 60)
    assert not mod.pool_reads_site(row("c", "https://youtube.com/@c"), 60)
    assert not mod.pool_reads_site(row("d", "https://d.gov", [{"channel_id": "UC1"}]), 60)
    assert mod.open_site_reads([row("b", "")], site_pool=4, recheck_after_days=60) is None


def test_a_dead_address_service_is_waited_on_once(monkeypatch: pytest.MonkeyPatch) -> None:
    dead, alive = vpn_refresh.IP_ECHO_URLS
    asked: list[str] = []

    def get(url: str, **_kw: Any) -> httpx.Response:
        asked.append(url)
        if url == dead:
            raise httpx.ConnectTimeout("down")
        return httpx.Response(200, text="203.0.113.9")

    monkeypatch.setattr(vpn_refresh, "_answered_last", "")
    monkeypatch.setattr(vpn_refresh.httpx, "get", get)
    assert vpn_refresh.public_ip() == "203.0.113.9"
    assert vpn_refresh.public_ip() == "203.0.113.9"
    assert asked == [dead, alive, alive]
