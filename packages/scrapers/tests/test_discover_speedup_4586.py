"""#4586: Discover reads websites first and several at once, trims handle guesses, batches loads, goes best first.

No network and no database: every request and load is a fake.
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
import signal
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self

import pytest
from scrapers.youtube import discover_speed as speed
from scrapers.youtube import load_missing_county_channels as mod
from scrapers.youtube.youtube_channel_discovery import SiteRead, YouTubeChannelDiscovery


# -- website first -------------------------------------------------------------------------------------------------
def _bare_discovery(
    monkeypatch: pytest.MonkeyPatch, *, existing: dict[str, dict[str, Any]]
) -> tuple[Any, list[str]]:
    """A ``YouTubeChannelDiscovery`` with no client: youtube.com probes answer from ``existing``; API calls recorded."""
    d = object.__new__(YouTubeChannelDiscovery)
    d.last_embedded_video_ids = []
    d.last_channel_probe_results = []
    d.api_key = "key"
    d.key_pool = type("Pool", (), {"has_keys": True})()
    calls: list[str] = []

    async def check(url: str, method: str) -> dict[str, Any] | None:
        calls.append(url)
        info = existing.get(url)
        return (
            {**info, "channel_url": url, "discovery_method": method} if info else None
        )

    async def api(*_a: Any, **_k: Any) -> list[dict[str, Any]]:
        calls.append("api")
        return []

    async def no_scrape(_url: str) -> list[str]:
        raise AssertionError("a website read by the pool is not read again")

    async def no_sleep(_s: float) -> None:
        return None

    monkeypatch.setattr(d, "_check_channel_exists", check, raising=False)
    monkeypatch.setattr(d, "_search_youtube_api", api, raising=False)
    monkeypatch.setattr(d, "_search_youtube_by_domain", api, raising=False)
    monkeypatch.setattr(d, "_scrape_website_for_channels", no_scrape, raising=False)
    monkeypatch.setattr(
        "scrapers.youtube.youtube_channel_discovery.asyncio.sleep", no_sleep
    )
    return d, calls


def test_a_channel_the_website_links_skips_the_guessed_handles_and_the_api(
    monkeypatch,
) -> None:
    linked = "https://www.youtube.com/@CityOfRyeAR"
    d, calls = _bare_discovery(
        monkeypatch, existing={linked: {"channel_id": "UCrye", "channel_title": "Rye"}}
    )
    site = SiteRead(channels=[linked], status="", embedded_video_ids=[])
    found = asyncio.run(
        d.discover_channels(
            city_name="Rye",
            state_code="AR",
            homepage_url="https://rye.example.gov",
            site=site,
            is_own_channel=lambda ch: "website" in str(ch.get("discovery_method")),
        )
    )
    assert [c["channel_id"] for c in found] == ["UCrye"]
    assert calls == [linked], (
        "no guessed handle and no API search after the website gave the channel"
    )
    assert set(d.last_phase_seconds) == {"site_links", "handles", "api"}


def test_without_a_site_channel_guessing_stops_at_the_first_own_channel(
    monkeypatch,
) -> None:
    first = "https://www.youtube.com/@CityOfRye"
    d, calls = _bare_discovery(
        monkeypatch,
        existing={first: {"channel_id": "UCown", "channel_title": "City of Rye"}},
    )

    def enrich(**kw: Any) -> dict[str, Any]:
        return dict(kw["channel"])

    monkeypatch.setattr(
        "scrapers.youtube.youtube_channel_enrich.enrich_channel", enrich
    )
    monkeypatch.setattr(
        "scrapers.youtube.pattern_match_gate.passes_pattern_match_gate",
        lambda **_k: True,
    )
    found = asyncio.run(
        d.discover_channels(
            city_name="Rye",
            state_code="AR",
            homepage_url="https://rye.example.gov",
            site=SiteRead(),
            is_own_channel=lambda ch: ch.get("channel_id") == "UCown",
        )
    )
    assert [c["channel_id"] for c in found] == ["UCown"]
    assert calls == [first], (
        "the first template hit, so no later template and no API search"
    )


def test_retired_handle_templates_are_gone() -> None:
    d = object.__new__(YouTubeChannelDiscovery)
    assert d._generate_handle_patterns("Rye", "AR", None) == [
        "CityOfRye",
        "RyeAR",
        "RyeArkansas",
        "CityRye",
    ]
    county = d._generate_handle_patterns(
        "Saline", "AR", "Saline County", include_city_patterns=False
    )
    assert county == ["SalineCounty", "SalineCountyAR"]


# -- the website-read pool -----------------------------------------------------------------------------------------
def test_the_pool_reads_several_hosts_at_once_but_one_request_per_host() -> None:
    in_flight: dict[str, int] = {}
    peak_host: dict[str, int] = {}
    peak_total = 0

    async def read(url: str) -> str:
        nonlocal peak_total
        host = speed.site_host(url)
        in_flight[host] = in_flight.get(host, 0) + 1
        peak_host[host] = max(peak_host.get(host, 0), in_flight[host])
        peak_total = max(peak_total, sum(in_flight.values()))
        await asyncio.sleep(0.01)
        in_flight[host] -= 1
        return url

    urls = [f"https://www.shared.gov/p{i}" for i in range(4)] + [
        f"https://t{i}.gov" for i in range(6)
    ]
    urls.append("http://shared.gov/other")  # same host without www.

    async def run() -> list[str]:
        pool = speed.SiteReadPool(read, size=3)
        for i, u in enumerate(urls):
            pool.prefetch(str(i), u)
        got = [await pool.get(str(i), u) for i, u in enumerate(urls)]
        await pool.close()
        return got

    assert asyncio.run(run()) == urls
    assert peak_host["shared.gov"] == 1, "never two requests in flight to one host"
    assert 1 < peak_total <= 3, "several hosts at once, never more than the pool size"


def test_a_read_that_raised_is_read_again_on_the_next_get() -> None:
    attempts: list[str] = []

    async def read(url: str) -> str:
        attempts.append(url)
        if len(attempts) == 1:
            raise RuntimeError("VPN down")
        return "ok"

    async def run() -> str:
        pool = speed.SiteReadPool(read, size=2)
        pool.prefetch("a", "https://a.gov")
        with pytest.raises(RuntimeError):
            await pool.get("a", "https://a.gov")
        return await pool.get("a", "https://a.gov")

    assert asyncio.run(run()) == "ok" and len(attempts) == 2


@pytest.mark.parametrize(
    "url,bad",
    [
        ("", False),
        ("https://www.cityofrye.gov/", False),
        ("cityofrye.gov", False),
        ("123 lee st", True),
        ("hardaway avenue west", True),
        ("http://localhost/", True),
        ("https://intranet", True),
    ],
)
def test_malformed_website_urls(url: str, bad: bool) -> None:
    assert speed.is_malformed_website_url(url) is bad


# -- the Discover loop ---------------------------------------------------------------------------------------------
def place(
    name: str,
    *,
    website: str | None = None,
    population: int | None = None,
    site_checked: bool = False,
):
    return {
        "jurisdiction_id": f"{name.lower()}_1",
        "geoid": name,
        "county_name": name,
        "entity": "municipalities",
        "jurisdiction_type": "municipality",
        "website_url": f"https://{name.lower()}.example.gov"
        if website is None
        else website,
        "scraped_youtube_channels": [],
        "site_checked_at": datetime.now(UTC) if site_checked else None,
        "population": population,
        "channel_checked_at": None,
    }


class Pooled:
    """Stands in for YouTubeChannelDiscovery with ``read_site``, so the loop uses the pool."""

    def __init__(
        self, *, found=(), spent: bool = False, stop_at: str = "", sigterm_at: str = ""
    ) -> None:
        self.found, self.spent, self.stop_at, self.sigterm_at = (
            set(found),
            spent,
            stop_at,
            sigterm_at,
        )
        self.reads: list[str] = []
        self.calls: list[dict[str, Any]] = []
        self.api_calls_skipped = 0
        self.key_pool = type("Pool", (), {"has_keys": True})()

    def __call__(self) -> Self:
        return self

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_a: object) -> None:
        return None

    def searches_spent(self) -> bool:
        return self.spent

    async def read_site(self, url: str) -> SiteRead:
        self.reads.append(url)
        return SiteRead(channels=[], seconds=0.5)

    async def discover_channels(self, **kw: Any) -> list[dict[str, Any]]:
        name = kw["city_name"]
        if name == self.stop_at:
            raise KeyboardInterrupt
        if name == self.sigterm_at:
            os.kill(
                os.getpid(), signal.SIGTERM
            )  # the dashboard's Stop (killpg, SIGTERM)
            await asyncio.sleep(0)
        self.calls.append(kw)
        if name in self.found:
            return [
                {
                    "channel_id": f"UC{name}",
                    "channel_url": f"https://www.youtube.com/channel/UC{name}",
                    "channel_title": f"City of {name}",
                    "discovery_method": "website_scrape",
                }
            ]
        if self.spent:
            self.api_calls_skipped += 1
        return []


@pytest.fixture()
def state(monkeypatch, tmp_path):
    log: list[tuple[str, str]] = []

    class Conn:
        def close(self) -> None:
            return None

    def load(csv_path, _state, **kw):
        with open(csv_path, encoding="utf-8") as f:
            names = [r["county_name"] for r in csv.DictReader(f)]
        log.append(("load", ",".join(names)))
        ok = [f"{n.lower()}_1" for n in names if n not in load.fails]
        Path(kw["results_path"]).write_text(json.dumps({"loaded": ok}))
        return 1 if len(ok) < len(names) else 0

    load.fails = set()
    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: Conn())
    monkeypatch.setattr(mod, "load_candidates_for_state", load)
    monkeypatch.setattr(
        mod,
        "stamp_channel_checked",
        lambda _c, **kw: log.append(("checked", kw["geoid"])) or True,
    )
    monkeypatch.setattr(
        mod,
        "stamp_site_checked",
        lambda _c, **kw: log.append(("site", kw["geoid"])) or True,
    )

    def run(search: Pooled, places: list[dict[str, Any]], **kw: Any) -> int:
        monkeypatch.setattr(mod, "YouTubeChannelDiscovery", search)
        monkeypatch.setattr(
            mod, "fetch_missing_jurisdictions", lambda *_a, **_kw: places
        )
        return mod.discover_one_state(
            "AL",
            "postgresql://x",
            output=str(tmp_path / "out.csv"),
            multi=False,
            skip_homepage_scrape=False,
            load=True,
            entities=("municipalities",),
            **kw,
        )

    run.log, run.load = log, load
    return run


def test_the_loop_hands_each_place_its_pooled_website_read(state) -> None:
    search = Pooled()
    state(search, [place("Alpha"), place("Beta")])
    assert sorted(search.reads) == [
        "https://alpha.example.gov",
        "https://beta.example.gov",
    ]
    assert all(
        isinstance(c["site"], SiteRead) and callable(c["is_own_channel"])
        for c in search.calls
    )


def test_a_malformed_website_is_not_read_and_is_counted(state) -> None:
    search = Pooled()
    timer = speed.DiscoverTimer()
    state(search, [place("Alpha", website="123 lee st")], timer=timer)
    assert search.reads == []
    assert (
        search.calls[0]["homepage_url"] is None
        and search.calls[0]["skip_handle_patterns"] is True
    )
    assert timer.malformed_urls == 1
    # The website check is done (nothing to read), so a rerun needs only the search.
    assert state.log == [("site", "Alpha"), ("checked", "Alpha")]


def test_with_the_quota_spent_the_site_is_stamped_but_not_the_search(state) -> None:
    search = Pooled(spent=True)
    state(search, [place("Alpha")])
    assert state.log == [("site", "Alpha")], (
        "no channel-checked stamp while the API search is still owed"
    )


def test_found_channels_load_in_one_batch_and_are_stamped_after_it(state) -> None:
    state(
        Pooled(found={"Alpha", "Gamma"}),
        [place("Alpha"), place("Beta"), place("Gamma")],
        load_batch_size=10,
    )
    assert [e for e in state.log if e[0] == "load"] == [("load", "Alpha,Gamma")]
    load_at = state.log.index(("load", "Alpha,Gamma"))
    assert (
        state.log.index(("checked", "Alpha")) > load_at
        and state.log.index(("checked", "Gamma")) > load_at
    )
    assert state.log.index(("checked", "Beta")) < load_at, (
        "a place with no channel is stamped at once"
    )


def test_a_full_batch_loads_mid_state(state) -> None:
    state(
        Pooled(found={"Alpha", "Beta", "Gamma"}),
        [place("Alpha"), place("Beta"), place("Gamma")],
        load_batch_size=2,
    )
    assert [e for e in state.log if e[0] == "load"] == [
        ("load", "Alpha,Beta"),
        ("load", "Gamma"),
    ]


def test_a_stop_loads_the_waiting_batch_before_the_run_ends(state) -> None:
    with pytest.raises(KeyboardInterrupt):
        state(
            Pooled(found={"Alpha"}, stop_at="Gamma"),
            [place("Alpha"), place("Beta"), place("Gamma")],
        )
    alpha = [e for e in state.log if "Alpha" in e[1]]
    assert alpha == [("load", "Alpha"), ("site", "Alpha"), ("checked", "Alpha")]
    assert not any(e[1] == "Gamma" for e in state.log)


@pytest.fixture()
def stop_handler():
    before = signal.getsignal(signal.SIGTERM)
    mod.install_stop_handler()
    yield
    signal.signal(signal.SIGTERM, before)


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM to self is POSIX only")
def test_the_stop_button_sigterm_loads_the_waiting_batch(state, stop_handler) -> None:
    with pytest.raises(KeyboardInterrupt):
        state(
            Pooled(found={"Alpha"}, sigterm_at="Gamma"),
            [place("Alpha"), place("Beta"), place("Gamma")],
        )
    alpha = [e for e in state.log if "Alpha" in e[1]]
    assert alpha == [("load", "Alpha"), ("site", "Alpha"), ("checked", "Alpha")]
    assert not any(e[1] == "Gamma" for e in state.log)


def test_main_installs_the_stop_handler() -> None:
    import inspect

    src = inspect.getsource(mod.main)  # follows the VPN decorator to main itself
    assert src.index("install_stop_handler()") < src.index("plan_passes(")


@pytest.mark.parametrize(
    ("url", "yt"),
    [
        ("https://www.youtube.com/@cityofrye", True),
        ("https://m.youtube.com/channel/UC1", True),
        ("youtu.be/abc", True),
        ("https://www.cityofrye.gov/", False),
        ("https://notyoutube.com/", False),
        ("", False),
    ],
)
def test_youtube_websites_are_read_in_the_loop_not_the_pool(url: str, yt: bool) -> None:
    assert speed.is_youtube_url(url) is yt


def test_only_the_places_the_loader_loaded_are_stamped(state) -> None:
    state.load.fails = {"Alpha"}
    state(Pooled(found={"Alpha", "Beta"}), [place("Alpha"), place("Beta")])
    assert ("checked", "Beta") in state.log
    assert not any(e[0] != "load" and e[1] == "Alpha" for e in state.log), (
        "Alpha stays in the queue"
    )


def test_found_batch_flushes_on_time_and_on_size() -> None:
    now = [0.0]
    loaded: list[list[str]] = []
    batch = speed.FoundBatch(
        lambda rs: loaded.append([r["jurisdiction_id"] for r in rs]) or True,
        max_rows=3,
        max_wait_seconds=60,
        clock=lambda: now[0],
    )
    stamped: list[str] = []
    batch.add({}, {"jurisdiction_id": "a"}, lambda: stamped.append("a"))
    assert not batch.due()
    now[0] = 61
    assert batch.due() and batch.flush_if_due() == 1
    assert loaded == [["a"]] and stamped == ["a"]
    for j in "bcd":
        batch.add({}, {"jurisdiction_id": j}, lambda j=j: stamped.append(j))
    assert batch.due() and batch.flush() == 3 and stamped == ["a", "b", "c", "d"]


# -- best first ----------------------------------------------------------------------------------------------------
def test_places_come_best_first_never_checked_before_rechecks() -> None:
    rows = [
        place("Small", population=900),
        place("Township"),  # no population
        place("Big", population=250_000),
        {
            **place("Recheck", population=900_000),
            "channel_checked_at": datetime(2026, 9, 1, tzinfo=UTC),
        },
        place("Mid", population=40_000),
    ]
    assert [r["county_name"] for r in mod.best_first(rows)] == [
        "Big",
        "Mid",
        "Small",
        "Township",
        "Recheck",
    ]


def test_queue_sql_orders_by_population_and_special_districts_by_staff() -> None:
    cities = mod.missing_jurisdictions_sql(
        entity="cities", with_cohort=False, recheck_after_days=60
    )
    assert "p.population DESC NULLS LAST" in cities and "p.population," in cities
    districts = mod.missing_jurisdictions_sql(
        entity="special_districts", with_cohort=False, recheck_after_days=60
    )
    assert "sd.full_time_employees DESC NULLS LAST" in districts
    assert mod.plan_passes(["AL"], ("cities", "special_districts"))[-1] == (
        None,
        "AL",
        ("special_districts",),
    )


# -- timing summary ------------------------------------------------------------------------------------------------
def test_timing_summary_every_50_places() -> None:
    now = [0.0]
    lines: list[str] = []
    timer = speed.DiscoverTimer(every=50, clock=lambda: now[0], log=lines.append)
    for _ in range(49):
        timer.add("handles", 2.0)
        assert timer.place_done() is None
    now[0] = 900.0
    timer.add("handles", 2.0)
    line = timer.place_done()
    assert line is not None and lines == [line]
    assert "50 places in 900 s (200 places/h)" in line and "handles 2.0" in line


# -- the in-process batch loader -----------------------------------------------------------------------------------
def test_catalog_loader_in_process_loads_every_row_in_one_process(
    monkeypatch, tmp_path
) -> None:
    from scrapers.youtube import load_channel_candidates_to_catalog as catalog

    csv_path = tmp_path / "c.csv"
    csv_path.write_text(
        "jurisdiction_id,county_name,jurisdiction_type,channel_id\n"
        "a_1,Alpha,municipality,UCa\nb_1,Beta,county,UCb\nc_1,Gamma,municipality,\n"
    )
    seen: list[list[dict[str, Any]]] = []

    def fake_load(specs, _args):
        seen.append(specs)
        return ["a_1"], 1

    monkeypatch.setattr(catalog, "load_specs_in_process", fake_load)
    monkeypatch.setattr(
        catalog.subprocess,
        "run",
        lambda *_a, **_k: pytest.fail("no child process per row"),
    )
    results = tmp_path / "done.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "x",
            "--input",
            str(csv_path),
            "--state",
            "AL",
            "--in-process",
            "--results",
            str(results),
        ],
    )
    assert catalog.main() == 1
    assert [(s["jurisdiction_id"], s["jurisdiction_type"]) for s in seen[0]] == [
        ("a_1", "municipality"),
        ("b_1", "county"),
    ]
    assert json.loads(results.read_text()) == {"loaded": ["a_1"]}
    assert mod.read_loaded_ids(results) == {"a_1"}


def test_load_candidates_asks_for_in_process_results(monkeypatch, tmp_path) -> None:
    seen: list[list[str]] = []
    csv_path = tmp_path / "c.csv"
    csv_path.write_text("jurisdiction_id\n")
    monkeypatch.setattr(
        mod.subprocess,
        "run",
        lambda argv, cwd=None, check=False: (
            seen.append(argv) or type("R", (), {"returncode": 0})()
        ),
    )
    assert (
        mod.load_candidates_for_state(
            csv_path, "AL", python="py", results_path=tmp_path / "r.json"
        )
        == 0
    )
    assert "--in-process" in seen[0] and seen[0][seen[0].index("--results") + 1] == str(
        tmp_path / "r.json"
    )


def test_a_failed_row_is_rolled_back_so_the_next_row_loads(monkeypatch) -> None:
    import argparse

    import core_lib.db
    import dotenv
    from scrapers.youtube import load_channel_candidates_to_catalog as catalog
    from scrapers.youtube import load_youtube_for_jurisdiction as lyj
    from scrapers.youtube import vpn_guard, youtube_api_keys

    events: list[str] = []

    class Conn:
        def rollback(self) -> None:
            events.append("rollback")

        def close(self) -> None:
            events.append("close")

    class Loader:
        def __init__(self, **_kw: Any) -> None:
            self.conn = Conn()

    def load_and_stamp(_loader, jurisdiction):
        if jurisdiction["jurisdiction_id"] == "a_1":
            raise RuntimeError("stamp failed")
        events.append(f"loaded {jurisdiction['jurisdiction_id']}")

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *_a, **_k: None)
    monkeypatch.setattr(vpn_guard, "require_vpn", lambda: None)
    monkeypatch.setattr(
        core_lib.db, "resolve_target_database_url", lambda _t: "postgresql://x"
    )
    monkeypatch.setattr(youtube_api_keys, "youtube_api_key", lambda: "k")
    monkeypatch.setattr(lyj, "YouTubeEventsLoader", Loader)
    monkeypatch.setattr(lyj, "_resolve_cookies_path", lambda _p: None)
    monkeypatch.setattr(lyj, "jurisdiction_payload", lambda state, **spec: dict(spec))
    monkeypatch.setattr(lyj, "load_and_stamp", load_and_stamp)
    args = argparse.Namespace(
        state="AL",
        max_videos=5,
        min_duration_seconds=0,
        days=30,
        load_transcripts=False,
        transcript_delay=0,
        cookies="",
        proxy="",
    )
    specs = [
        {"jurisdiction_id": "a_1", "jurisdiction_name": "Alpha", "channel_id": "UCa"},
        {"jurisdiction_id": "b_1", "jurisdiction_name": "Beta", "channel_id": "UCb"},
    ]
    assert catalog.load_specs_in_process(specs, args) == (["b_1"], 1)
    assert events == ["rollback", "loaded b_1", "close"]


# -- #4686: one YouTube search per place, entity-ranked best_first ---------------------------------------------------
def test_one_youtube_search_per_place_domain_when_website_exists(monkeypatch) -> None:
    d, _ = _bare_discovery(monkeypatch, existing={})
    ran: list[str] = []

    async def name_search(*_a: Any, **_k: Any) -> list[dict[str, Any]]:
        ran.append("name")
        return []

    async def domain_search(*_a: Any, **_k: Any) -> list[dict[str, Any]]:
        ran.append("domain")
        return []

    monkeypatch.setattr(d, "_search_youtube_api", name_search, raising=False)
    monkeypatch.setattr(d, "_search_youtube_by_domain", domain_search, raising=False)
    site = SiteRead(channels=[], status="", embedded_video_ids=[])

    asyncio.run(d.discover_channels(city_name="Rye", state_code="AR", homepage_url="https://rye.example.gov", site=site))
    assert ran == ["domain"], "a place with a usable website gets only the domain search"

    ran.clear()
    asyncio.run(d.discover_channels(city_name="Rye", state_code="AR", homepage_url=None, site=site))
    assert ran == ["name"], "a place without a website gets only the name search"

    ran.clear()
    asyncio.run(d.discover_channels(city_name="Rye", state_code="AR", homepage_url="not-a-url", site=site))
    assert ran == ["name"], "a place without a usable host falls back to the name search"


def test_best_first_orders_entities_then_population_4686() -> None:
    rows = [
        {**place("SpecDist", population=999_999), "entity": "special_districts"},
        {**place("Town", population=500_000), "entity": "townships"},
        {**place("District", population=400_000), "entity": "school_districts"},
        {**place("SmallCity", population=10_000), "entity": "cities"},
        {**place("BigCity", population=200_000), "entity": "cities"},
        {**place("County", population=5_000), "entity": "counties"},
        {
            **place("RecheckCounty", population=900_000),
            "entity": "counties",
            "channel_checked_at": datetime(2026, 9, 1, tzinfo=UTC),
        },
    ]
    assert [r["county_name"] for r in mod.best_first(rows)] == [
        "County",
        "BigCity",
        "SmallCity",
        "Town",  # towns before school districts (#4937)
        "District",
        "SpecDist",
        "RecheckCounty",
    ]
