"""#4108: a Discover run that stops keeps the channels it found, and a restart doesn't repeat finished checks.

No network and no database."""

from __future__ import annotations

import asyncio
import csv
from datetime import UTC, datetime
from typing import Any, Self

import pytest
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube import youtube_api_keys as yk
from scrapers.youtube.reopen_lost_channels import lost_places, reopen
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


def place(name: str, *, site_checked: bool = False, website: bool = True) -> dict[str, Any]:
    return {
        "jurisdiction_id": f"{name.lower()}_1",
        "geoid": name,
        "county_name": name,
        "entity": "municipalities",
        "jurisdiction_type": "municipality",
        "website_url": f"https://{name.lower()}.example.gov" if website else "",
        "scraped_youtube_channels": [],
        "site_checked_at": datetime.now(UTC) if site_checked else None,
    }


def channel(name: str) -> dict[str, Any]:
    return {
        "channel_id": f"UC{name}",
        "channel_url": f"https://www.youtube.com/channel/UC{name}",
        "channel_title": f"City of {name}, AL",
        "discovery_method": "website_scrape",
    }


class Search:
    """Stands in for YouTubeChannelDiscovery: who has a channel, when the keys are out, and where the run is stopped."""

    def __init__(self, *, found=(), spent=lambda: False, stop_at: str = "") -> None:
        self.found, self.spent, self.stop_at = set(found), spent, stop_at
        self.calls: list[dict[str, Any]] = []
        self.api_calls_skipped = 0

    def __call__(self) -> Search:
        return self

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_a: object) -> None:
        return None

    def searches_spent(self) -> bool:
        return self.spent()

    async def discover_channels(self, **kw: Any) -> list[dict[str, Any]]:
        name = kw["city_name"]
        if name == self.stop_at:
            raise KeyboardInterrupt
        self.calls.append(kw)
        if name in self.found:
            return [channel(name)]
        if self.spent():
            self.api_calls_skipped += 1
        return []

    @property
    def names(self) -> list[str]:
        return [c["city_name"] for c in self.calls]


@pytest.fixture()
def state(monkeypatch, tmp_path):
    """Runs ``discover_one_state`` over given places; records what was loaded and stamped, in order."""
    log: list[tuple[str, str]] = []

    class Conn:
        def close(self) -> None:
            return None

    def load(csv_path, _state, **_kw):
        with open(csv_path, encoding="utf-8") as f:
            names = [r["county_name"] for r in csv.DictReader(f)]
        log.extend(("load", n) for n in names)
        return 1 if any(n in load.fails for n in names) else 0

    load.fails = set()
    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: Conn())
    monkeypatch.setattr(mod, "load_candidates_for_state", load)
    monkeypatch.setattr(mod, "stamp_channel_checked", lambda _c, **kw: log.append(("checked", kw["geoid"])) or True)
    monkeypatch.setattr(mod, "stamp_site_checked", lambda _c, **kw: log.append(("site", kw["geoid"])) or True)

    def run(search: Search, places: list[dict[str, Any]], *, with_load: bool = True) -> int:
        monkeypatch.setattr(mod, "YouTubeChannelDiscovery", search)
        monkeypatch.setattr(mod, "fetch_missing_jurisdictions", lambda *_a, **_kw: places)
        return mod.discover_one_state(
            "AL", "postgresql://x", output=str(tmp_path / "out.csv"), multi=False, skip_homepage_scrape=False,
            load=with_load, entities=("municipalities",),
        )

    run.log, run.load = log, load
    return run


def test_a_stop_mid_state_keeps_every_channel_found_before_it(state) -> None:
    with pytest.raises(KeyboardInterrupt):
        state(Search(found={"Alpha"}, stop_at="Gamma"), [place("Alpha"), place("Beta"), place("Gamma")])
    # Loaded first, marked checked after: a stop between the two repeats the place instead of losing its channel.
    # Found channels load in batches (#4586); the stop loads the waiting batch before the run ends.
    alpha = [e for e in state.log if e[1] == "Alpha"]
    assert alpha == [("load", "Alpha"), ("site", "Alpha"), ("checked", "Alpha")]
    assert ("checked", "Beta") in state.log and not any(n == "Gamma" for _, n in state.log)


def test_a_failed_load_leaves_the_place_in_the_queue(state) -> None:
    state.load.fails = {"Alpha"}
    assert state(Search(found={"Alpha"}), [place("Alpha"), place("Beta")]) == 1
    assert [e for e in state.log if e[1] == "Alpha"] == [("load", "Alpha")]
    assert ("checked", "Beta") in state.log


def test_without_load_a_found_place_waits_for_its_loader(state) -> None:
    assert state(Search(found={"Alpha"}), [place("Alpha"), place("Beta")], with_load=False) == 1
    assert state.log == [("site", "Beta"), ("checked", "Beta")]


def test_a_restart_with_the_keys_out_goes_straight_to_new_places(state) -> None:
    search = Search(spent=lambda: True)
    state(search, [place("Alpha", site_checked=True), place("Nosite", website=False), place("Gamma")])
    assert search.names == ["Gamma"], "Alpha and Nosite need only the search, which can't run"
    assert state.log == [("site", "Gamma")], "and nothing is marked checked without its search"


def test_places_left_for_the_search_are_tried_again_when_a_key_is_back(state) -> None:
    search = Search(found={"Alpha"})
    search.spent = lambda: not search.calls  # out at the start, back after the first place
    state(search, [place("Alpha", site_checked=True), place("Gamma")])
    assert search.names == ["Gamma", "Alpha"]
    assert ("load", "Alpha") in state.log and ("checked", "Alpha") in state.log


def test_guessed_handles_are_tried_once_and_only_with_a_website(state) -> None:
    search = Search()
    state(search, [place("Alpha"), place("Beta", site_checked=True), place("Nosite", website=False)])
    assert {c["city_name"]: (c["skip_handle_patterns"], c["skip_website_scrape"]) for c in search.calls} == {
        "Alpha": (False, False), "Beta": (True, True), "Nosite": (True, False),
    }


def test_skip_handle_patterns_requests_no_handle(monkeypatch) -> None:
    async def go() -> list[str]:
        d = YouTubeChannelDiscovery(youtube_api_key=None)
        d.api_key = None
        d.key_pool._entries = []
        asked: list[str] = []

        async def check(url: str, _method: str):
            asked.append(url)

        async def no_links(_url: str) -> list[str]:
            return []

        async def no_wait(_s: float) -> None:
            return None

        monkeypatch.setattr(d, "_check_channel_exists", check)
        monkeypatch.setattr(d, "_scrape_website_for_channels", no_links)
        monkeypatch.setattr("scrapers.youtube.youtube_channel_discovery.asyncio.sleep", no_wait)
        kw = {"city_name": "Alpha", "state_code": "AL", "homepage_url": "https://alpha.example.gov"}
        try:
            await d.discover_channels(**kw, skip_handle_patterns=True)
            assert asked == []
            await d.discover_channels(**kw)
        finally:
            await d.close()
        return asked

    assert asyncio.run(go())


def test_searches_are_spent_only_when_every_set_key_is_out(monkeypatch, tmp_path) -> None:
    for name in [yk.KEY_ENV] + [f"{yk.KEY_ENV}_{i}" for i in range(1, yk.MAX_NUMBERED_KEYS + 1)]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(yk.STATE_FILE_ENV, str(tmp_path / "state.json"))
    monkeypatch.setattr(yk, "_DEFAULT_POOL", None)
    assert YouTubeChannelDiscovery().searches_spent() is False, "no key at all: there is no search to wait for"
    monkeypatch.setattr(yk, "_DEFAULT_POOL", None)
    monkeypatch.setenv(yk.KEY_ENV, "k0")
    monkeypatch.setenv(f"{yk.KEY_ENV}_2", "k2")
    d = YouTubeChannelDiscovery()
    d.key_pool.mark_search_exhausted("k0")
    assert d.searches_spent() is False
    d.key_pool.mark_search_exhausted("k2")
    assert d.searches_spent() is True


LOG = """\
2026-12-13 20:00:00.100 | INFO     | scrapers.youtube.x:discover_channels:252 - Discovering YouTube channels for Autauga, AL
2026-12-13 20:00:30.100 | SUCCESS  | scrapers.youtube.x:discover_channels:474 - ✓ Total channels found: 2
2026-12-13 20:01:00.100 | SUCCESS  | __main__:discover_one_state:1049 - Wrote 1 rows to /tmp/c_AL.csv (1 with candidate channel_id)
{'loaded_ok': 1, 'skipped_no_channel': 0, 'failed': 0}
2026-12-13 20:02:00.100 | INFO     | scrapers.youtube.x:discover_channels:252 - Discovering YouTube channels for Bartow, GA
2026-12-13 20:02:30.100 | SUCCESS  | scrapers.youtube.x:discover_channels:474 - ✓ Total channels found: 1
2026-12-13 20:03:00.100 | INFO     | scrapers.youtube.x:discover_channels:252 - Discovering YouTube channels for Coweta, GA
2026-12-13 20:03:30.100 | SUCCESS  | scrapers.youtube.x:discover_channels:474 - ✓ Total channels found: 0
"""


def test_the_log_names_only_places_found_in_an_unfinished_state() -> None:
    (lost,) = lost_places(LOG.splitlines(keepends=True))
    assert (lost.name, lost.state) == ("Bartow", "GA")
    assert (lost.last - lost.first).total_seconds() == 90
    assert lost_places([]) == []


def test_a_run_stopped_while_loading_a_state_is_not_finished() -> None:
    lines = LOG.splitlines()[:3]
    assert [p.name for p in lost_places(lines)] == ["Autauga"], "the list was written, but its load never ended"
    none_kept = lines[2].replace("(1 with", "(0 with")
    assert lost_places([*lines[:2], none_kept]) == [], "nothing passed the checks, so there was nothing to load"


@pytest.mark.parametrize("apply", [False, True])
def test_reopen_lists_by_default_and_clears_both_stamps_with_apply(apply: bool) -> None:
    sql: list[str] = []

    class Conn:
        commits = 0

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def execute(self, q, _params):
            sql.append(q)

        def fetchall(self):
            return [("bartow_13015",)]

        def commit(self):
            self.commits += 1

    conn = Conn()
    assert reopen(conn, lost_places(LOG.splitlines()), apply=apply) == ["bartow_13015"]
    assert conn.commits == int(apply)
    assert all(("SET channel_checked_at = NULL, site_checked_at = NULL" in q) is apply for q in sql)
    assert all("BETWEEN" in q and "NOT EXISTS" in q for q in sql)
