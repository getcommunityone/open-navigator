"""#2555: hand-checked USAGov directory overrides replace dead seeds; MN is a slow host."""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import urlparse

import httpx
from scrapers.state_directories.crawl import (
    OVERRIDES_CSV,
    SLOW_MIN_INTERVAL_S,
    SLOW_TIMEOUT_S,
    Fetcher,
    HostThrottle,
    crawl_state,
    load_directory_overrides,
)


def test_repo_overrides_csv_covers_stale_usagov_states():
    rows = load_directory_overrides(OVERRIDES_CSV)
    assert set(rows) >= {"CO", "ID", "MD", "NM", "OH", "PA", "WV", "WY"}
    for code, url in rows.items():
        assert code.isalpha() and len(code) == 2
        assert url.startswith("https://")


def test_load_directory_overrides_reads_csv(tmp_path: Path):
    path = tmp_path / "overrides.csv"
    path.write_text(
        "state_code,directory_url,reason\n"
        "CO,https://example.gov/co,dead seed\n"
        "id,https://example.gov/id,dead seed\n",
        encoding="utf-8",
    )
    assert load_directory_overrides(path) == {
        "CO": "https://example.gov/co",
        "ID": "https://example.gov/id",
    }


def test_load_directory_overrides_missing_file(tmp_path: Path):
    assert load_directory_overrides(tmp_path / "missing.csv") == {}


def test_minnesota_seed_is_marked_slow(tmp_path: Path):
    seed = "https://mn.gov/portal/government/local/"
    seed_host = urlparse(seed).hostname
    assert seed_host == "mn.gov"

    async def run() -> None:
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    200,
                    text="<html><body><a href='/cities'>city list</a></body></html>",
                    headers={"content-type": "text/html"},
                )
            ),
            timeout=1.0,
        )
        fetcher = Fetcher(client, HostThrottle(min_interval=0))
        async with client:
            await crawl_state(
                "MN",
                seed,
                fetcher,
                cache_dir=tmp_path,
                depth=0,
                max_pages=1,
            )
        # Host equality (not substring-in-URL): production registers via host_of(seed).
        assert any(host == seed_host for host in fetcher.slow_hosts)
        assert fetcher.throttle._delay[seed_host] == SLOW_MIN_INTERVAL_S
        assert fetcher._timeout_for(seed_host) == SLOW_TIMEOUT_S

    asyncio.run(run())


def test_slow_host_timeout_is_retried_once():
    calls = {"n": 0}

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ReadTimeout("slow")
        return httpx.Response(
            200,
            text="<html><body>city directory</body></html>",
            headers={"content-type": "text/html"},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=1.0)
    fetcher = Fetcher(client, HostThrottle(min_interval=0))
    fetcher.slow_hosts.add("example.gov")

    async def run() -> None:
        async with client:
            outcome, payload = await fetcher.fetch("https://example.gov/cities")
            assert outcome == "ok"
            assert isinstance(payload, httpx.Response)

    asyncio.run(run())
    assert calls["n"] == 2
