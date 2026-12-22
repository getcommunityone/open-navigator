"""The Discover offload worker: reads a todo batch, writes done rows import accepts (#4687). No network."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from scrapers.youtube.discover_offload import ALLOWED_OUTCOMES, import_done_jsonl
from scrapers.youtube.discover_offload_worker import (
    outcome_for,
    read_todo_jsonl,
    run_worker,
    write_done_jsonl,
)

NOW = datetime(2026, 12, 19, 18, 0, tzinfo=UTC)
CHANNEL = "https://www.youtube.com/@exampletownship"


@dataclass
class FakeSite:
    channels: list[str] = field(default_factory=list)
    status: str = ""
    embedded_video_ids: list[str] = field(default_factory=list)


def _row(jid: str, url: str, lease: datetime | None = None) -> dict:
    return {
        "jurisdiction_id": jid,
        "entity": "township",
        "state_code": "NJ",
        "geoid": "3400100000",
        "website_url": url,
        "lease_until": (lease or NOW + timedelta(hours=2)).isoformat(),
    }


def test_outcome_for_maps_every_reader_status():
    assert outcome_for("", [CHANNEL]) == "ok"
    assert outcome_for("", []) == "no_links"
    assert outcome_for("blocked:http_403", []) == "blocked_403"
    assert outcome_for("blocked:http_429", []) == "rate_limited_429"
    assert outcome_for("blocked:cloudflare", []) == "bot_check"
    assert outcome_for("fetch_failed", []) == "error"
    for status in ("", "blocked:http_403", "blocked:http_429", "blocked:x", "other"):
        assert outcome_for(status, []) in ALLOWED_OUTCOMES


def test_worker_reads_each_site_once_and_keeps_batch_order():
    reads: list[str] = []
    sites = {
        "https://a.example.gov/": FakeSite(
            channels=[CHANNEL], embedded_video_ids=["abcdefghijk"]
        ),
        "https://b.example.gov/": FakeSite(),
        "https://c.example.gov/": FakeSite(status="blocked:http_403"),
    }

    async def read(url: str):
        reads.append(url)
        return sites[url]

    rows = [
        _row("j1", "https://a.example.gov/"),
        _row("j2", "https://b.example.gov/"),
        _row("j3", "https://c.example.gov/"),
    ]
    done, stats = asyncio.run(run_worker(rows, read, now=lambda: NOW))
    assert sorted(reads) == sorted(sites)
    assert [d["jurisdiction_id"] for d in done] == ["j1", "j2", "j3"]
    assert [d["outcome"] for d in done] == ["ok", "no_links", "blocked_403"]
    assert done[0]["youtube_links"] == [CHANNEL]
    assert done[0]["embedded_video_ids"] == ["abcdefghijk"]
    assert stats.read == 3 and stats.outcomes["ok"] == 1


def test_worker_skips_rows_whose_lease_ran_out():
    async def read(url: str):
        raise AssertionError("an expired row must not be read")

    rows = [_row("j1", "https://a.example.gov/", lease=NOW - timedelta(minutes=1))]
    done, stats = asyncio.run(run_worker(rows, read, now=lambda: NOW))
    assert done == [] and stats.skipped_expired == 1


def test_a_failing_or_slow_site_is_that_sites_outcome_only():
    async def read(url: str):
        if "slow" in url:
            await asyncio.sleep(5)
        if "boom" in url:
            raise RuntimeError("connection reset")
        return FakeSite()

    rows = [
        _row("j1", "https://slow.example.gov/"),
        _row("j2", "https://boom.example.gov/"),
        _row("j3", "https://ok.example.gov/"),
    ]
    done, _ = asyncio.run(run_worker(rows, read, site_timeout=0.05, now=lambda: NOW))
    assert [d["outcome"] for d in done] == ["timeout", "error", "no_links"]


def test_one_read_at_a_time_per_host():
    active: dict[str, int] = {}
    peak: dict[str, int] = {}

    async def read(url: str):
        host = url.split("/")[2]
        active[host] = active.get(host, 0) + 1
        peak[host] = max(peak.get(host, 0), active[host])
        await asyncio.sleep(0.01)
        active[host] -= 1
        return FakeSite()

    rows = [_row(f"j{i}", f"https://shared.example.gov/p{i}") for i in range(4)]
    rows += [_row("k1", "https://other.example.gov/")]
    asyncio.run(run_worker(rows, read, pool_size=8, now=lambda: NOW))
    assert peak["shared.example.gov"] == 1


def test_done_file_round_trips_through_import(tmp_path: Path):
    todo = tmp_path / "todo" / "batch-001.jsonl"
    todo.parent.mkdir()
    todo.write_text(
        json.dumps(_row("j1", "https://a.example.gov/"))
        + "\nnot json\n"
        + json.dumps(_row("j2", "https://b.example.gov/"))
        + "\n",
        encoding="utf-8",
    )
    rows = read_todo_jsonl(todo)
    assert [r["jurisdiction_id"] for r in rows] == ["j1", "j2"]

    async def read(url: str):
        return (
            FakeSite(channels=[CHANNEL])
            if "a." in url
            else FakeSite(status="blocked:http_429")
        )

    done, _ = asyncio.run(run_worker(rows, read, now=lambda: NOW))
    out = tmp_path / "done" / "batch-001.jsonl"
    assert write_done_jsonl(done, out) == 2

    stamped: list[str] = []
    linked: list[tuple[str, list[str]]] = []
    stats = import_done_jsonl(
        out,
        on_site_checked=lambda r: stamped.append(r["jurisdiction_id"]),
        on_links=lambda r, links: linked.append((r["jurisdiction_id"], links)),
    )
    assert stats.imported == 2 and stats.skipped_invalid == 0
    assert stamped == ["j1"]  # a 429 is never stamped
    assert linked == [("j1", [CHANNEL])]
    assert stats.stopped == 1


def test_time_waiting_for_a_slot_does_not_count_against_the_timeout():
    async def read(url: str):
        await asyncio.sleep(0.05)
        return FakeSite()

    # One slot, four sites of 0.05 s each: the last waits 0.15 s for its turn, more than the 0.1 s timeout.
    rows = [_row(f"j{i}", f"https://s{i}.example.gov/") for i in range(4)]
    done, stats = asyncio.run(
        run_worker(rows, read, pool_size=1, site_timeout=0.1, now=lambda: NOW)
    )
    assert [d["outcome"] for d in done] == ["no_links"] * 4
    assert max(stats.seconds) < 0.1


def test_a_lease_that_runs_out_while_waiting_skips_the_read():
    clock = {"now": NOW}
    reads: list[str] = []

    async def read(url: str):
        reads.append(url)
        clock["now"] = NOW + timedelta(
            hours=3
        )  # the first read outlasts the second row's lease
        return FakeSite()

    rows = [
        _row("j1", "https://a.example.gov/", lease=NOW + timedelta(hours=4)),
        _row("j2", "https://b.example.gov/", lease=NOW + timedelta(hours=2)),
    ]
    done, stats = asyncio.run(
        run_worker(rows, read, pool_size=1, now=lambda: clock["now"])
    )
    assert reads == ["https://a.example.gov/"]
    assert [d["jurisdiction_id"] for d in done] == ["j1"]
    assert stats.skipped_expired == 1
