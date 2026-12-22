"""#4887: VidNavigator's YouTube search runs alongside the YouTube Data API search in channel discovery.

No network: every HTTP call is a fake, and the spend file lives in a temporary folder."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any

import httpx
import pytest
from loguru import logger
from scrapers.youtube import youtube_api_keys as yk
from scrapers.youtube import youtube_channel_discovery as ycd
from scrapers.youtube.vidnavigator_search import (
    VidNavigatorSearch,
    billing_period_start,
    channel_title,
    channels_from_videos,
    estimated_credits,
    meeting_query,
)
from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for name in [yk.KEY_ENV] + [f"{yk.KEY_ENV}_{i}" for i in range(1, yk.MAX_NUMBERED_KEYS + 1)]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(yk.STATE_FILE_ENV, str(tmp_path / "keys.json"))
    monkeypatch.setattr(yk, "_DEFAULT_POOL", None)


@pytest.fixture
def warnings():
    seen: list[str] = []
    sink = logger.add(lambda m: seen.append(m.record["message"]), level="WARNING")
    yield seen
    logger.remove(sink)


def video(cid: str, channel: str, title: str = "Council Meeting", **extra: Any) -> dict[str, Any]:
    return {
        "id": "abcdefghijk",
        "title": title,
        "channel": channel,
        "channel_id": cid,
        "channel_url": f"https://www.youtube.com/@{cid}",
        "is_short": False,
        "is_live": False,
        "is_upcoming": False,
        **extra,
    }


def answer(results: list[dict[str, Any]], credits: float | None = 0.005) -> dict[str, Any]:
    body: dict[str, Any] = {"status": "success", "data": {"results": results, "next_cursor": None}}
    if credits is not None:
        body["usage"] = {"total_credits": credits}
    return body


def client_returning(*responses: httpx.Response | Exception, seen: list[dict] | None = None) -> httpx.AsyncClient:
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append({"url": str(request.url), "body": json.loads(request.content), "key": request.headers.get("x-api-key")})
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def searcher(tmp_path, *responses, cap: float = 20.0, today: date = date(2026, 12, 20), seen=None) -> VidNavigatorSearch:
    return VidNavigatorSearch(
        "test-key",
        monthly_credits=cap,
        state_file=tmp_path / "vn.json",
        client=client_returning(*responses, seen=seen),
        today=lambda: today,
    )


# -- the client ------------------------------------------------------------------------------------------------


def test_search_sends_listing_mode_and_records_the_spend(tmp_path):
    seen: list[dict] = []
    vn = searcher(tmp_path, httpx.Response(200, json=answer([video("UCaaa", "City of A")])), seen=seen)
    out = run(vn.search_videos("A AL council meeting"))
    assert out and out[0]["channel_id"] == "UCaaa"
    assert seen[0]["url"] == "https://api.vidnavigator.com/v1/youtube/search"
    assert seen[0]["body"]["analyze"] is False and seen[0]["body"]["type"] == "videos"
    assert seen[0]["key"] == "test-key"
    state = json.loads((tmp_path / "vn.json").read_text())
    assert state == {"period_start": "2026-11-25", "credits": 0.005, "calls": 1}
    assert "test-key" not in (tmp_path / "vn.json").read_text()


def test_an_empty_listing_is_a_finished_search(tmp_path):
    vn = searcher(tmp_path, httpx.Response(200, json=answer([])))
    assert run(vn.search_videos("Nowhere AL council meeting")) == []


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(429, json={"status": "error", "error": "rate_limit_exceeded"}),
        httpx.Response(500, text="<html>oops</html>"),
        httpx.Response(200, json={"status": "error", "error": "invalid_parameter"}),
        httpx.ConnectError("down"),
    ],
)
def test_a_failed_call_is_never_reported_as_found_nothing(tmp_path, response):
    vn = searcher(tmp_path, response)
    assert run(vn.search_videos("A AL council meeting")) is None
    assert vn.failures == 1
    assert not (tmp_path / "vn.json").exists()  # nothing charged


def test_the_cap_stops_search_and_logs_once(tmp_path, warnings):
    (tmp_path / "vn.json").write_text(json.dumps({"period_start": "2026-11-25", "credits": 0.998, "calls": 200}))
    vn = searcher(tmp_path, cap=1.0)
    assert not vn.can_search()
    assert run(vn.search_videos("A")) is None
    assert run(vn.search_videos("B")) is None
    assert sum("VidNavigator search stopped" in w for w in warnings) == 1


def test_a_new_billing_period_starts_from_zero(tmp_path):
    (tmp_path / "vn.json").write_text(json.dumps({"period_start": "2026-11-25", "credits": 5.0, "calls": 1000}))
    vn = searcher(tmp_path, cap=1.0, today=date(2026, 12, 25))
    assert vn.spent() == 0.0 and vn.can_search()


def test_no_key_or_switched_off_never_searches(tmp_path):
    assert not VidNavigatorSearch.from_env({}, state_file=tmp_path / "vn.json").can_search()
    off = VidNavigatorSearch.from_env(
        {"VIDNAVIGATOR_API_KEY": "k", "VIDNAVIGATOR_SEARCH": "0"}, state_file=tmp_path / "vn.json"
    )
    assert not off.enabled
    on = VidNavigatorSearch.from_env(
        {"VIDNAVIGATOR_API_KEY": "k", "VIDNAVIGATOR_SEARCH_MONTHLY_CREDITS": "3"}, state_file=tmp_path / "vn.json"
    )
    assert on.enabled and on.monthly_credits == 3.0


def test_an_answered_query_is_served_from_the_cache_for_free(tmp_path):
    seen: list[dict] = []
    vn = searcher(tmp_path, httpx.Response(200, json=answer([video("UCaaa", "City of A")])), seen=seen)
    first = run(vn.search_videos("A AL council meeting"))
    again = run(vn.search_videos("a al council meeting "))  # same words, other case and spacing
    assert len(seen) == 1, "the second search must not reach VidNavigator"
    assert [r["channel_id"] for r in again] == [r["channel_id"] for r in first] == ["UCaaa"]
    assert vn.cache_hits == 1 and vn.spent() == 0.005


def test_an_old_cache_entry_is_searched_again(tmp_path):
    seen: list[dict] = []
    vn = searcher(
        tmp_path,
        httpx.Response(200, json=answer([video("UCaaa", "City of A")])),
        httpx.Response(200, json=answer([video("UCbbb", "City of A")])),
        seen=seen,
    )
    vn.cache_days = 0
    run(vn.search_videos("A AL council meeting"))
    run(vn.search_videos("A AL council meeting"))
    assert len(seen) == 2


@pytest.mark.parametrize("status", [401, 402, 403])
def test_an_account_refusal_stops_search_for_the_run(tmp_path, status, warnings):
    seen: list[dict] = []
    vn = searcher(tmp_path, httpx.Response(status, json={"status": "error", "error": "no"}), seen=seen)
    assert run(vn.search_videos("A")) is None
    assert run(vn.search_videos("B")) is None
    assert len(seen) == 1 and not vn.can_search()
    assert sum("stopped for this run" in w for w in warnings) == 1


def test_five_failures_in_a_row_stop_search_for_the_run(tmp_path):
    seen: list[dict] = []
    vn = searcher(tmp_path, *[httpx.Response(500, text="x")] * 6, seen=seen)
    for i in range(6):
        run(vn.search_videos(f"Q{i}"))
    assert len(seen) == 5 and vn.stopped_reason == "5 failures in a row"


def test_a_success_resets_the_failure_count(tmp_path):
    responses = [httpx.Response(500, text="x")] * 4 + [httpx.Response(200, json=answer([]))] + [
        httpx.Response(500, text="x")
    ] * 4
    vn = searcher(tmp_path, *responses)
    for i in range(9):
        run(vn.search_videos(f"Q{i}"))
    assert vn.stopped_reason is None


def test_a_spend_file_that_cannot_be_written_keeps_the_paid_results(tmp_path, monkeypatch):
    vn = searcher(tmp_path, httpx.Response(200, json=answer([video("UCaaa", "City of A")])))

    def refuse(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr("scrapers.youtube.vidnavigator_search.tempfile.mkstemp", refuse)
    out = run(vn.search_videos("A AL council meeting"))
    assert out and out[0]["channel_id"] == "UCaaa"


def test_the_spend_file_is_written_whole(tmp_path):
    vn = searcher(tmp_path, *[httpx.Response(200, json=answer([]))] * 3)
    for q in ("A", "B", "C"):
        run(vn.search_videos(q))
    state = json.loads((tmp_path / "vn.json").read_text())
    assert state["calls"] == 3 and state["credits"] == 0.015
    assert not [p.name for p in tmp_path.iterdir() if p.name.startswith(".vidnavigator_search_state.")]


def test_billing_period_and_cost_helpers():
    assert billing_period_start(date(2026, 12, 24)) == date(2026, 11, 25)
    assert billing_period_start(date(2026, 12, 25)) == date(2026, 12, 25)
    assert billing_period_start(date(2027, 1, 3)) == date(2026, 12, 25)
    assert estimated_credits(0) == estimated_credits(20) == 0.005
    assert estimated_credits(100) == 0.02


def test_channel_names_and_queries():
    assert channel_title("City of Tuscaloosa (TuscaloosaCity)") == "City of Tuscaloosa"
    assert channel_title("City of Auburn (AL)") == "City of Auburn (AL)"
    assert meeting_query("Tuscaloosa", "AL", is_county=False) == "Tuscaloosa AL council meeting"
    assert meeting_query("Tuscaloosa County", "AL", is_county=True) == "Tuscaloosa County AL commission meeting"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Valdez City School District", "Valdez City School District AK school board meeting"),
        ("Anchorage Schools", "Anchorage Schools AK school board meeting"),
        ("Katy ISD", "Katy ISD AK school board meeting"),
        ("Maricopa Unified School District", "Maricopa Unified School District AK school board meeting"),
        ("Hanover Township", "Hanover Township AK board meeting"),
        ("Matanuska Water District", "Matanuska Water District AK board meeting"),
        ("Port Authority", "Port Authority AK board meeting"),
        ("Juneau", "Juneau AK council meeting"),
        ("Boardman", "Boardman AK council meeting"),  # "board" only as a whole word
        ("District Heights", "District Heights AK council meeting"),  # a city: "district" counts only after word one
        ("Township of Hanover", "Township of Hanover AK board meeting"),
        ("Unified Government of Wyandotte County", "Unified Government of Wyandotte County AK council meeting"),
    ],
)
def test_queries_name_the_body_that_meets_4922(name, expected):
    assert meeting_query(name, "AK", is_county=False) == expected


def test_videos_group_by_channel_most_hits_first():
    videos = [
        video("UCbbb", "News 5"),
        video("UCaaa", "City of A (CityOfA)", "Council Meeting - Dec 1"),
        video("UCaaa", "City of A (CityOfA)", "Council Meeting - Dec 15"),
        video("UCccc", "Shorts Guy", is_short=True),
        video("not-a-channel", "Odd"),
    ]
    grouped = channels_from_videos(videos)
    assert [c["channel_id"] for c in grouped] == ["UCaaa", "UCbbb"]
    assert grouped[0]["vidnavigator_hits"] == 2
    assert grouped[0]["channel_title"] == "City of A"
    assert grouped[0]["channel_url"] == "https://www.youtube.com/channel/UCaaa"


# -- discovery: both searches --------------------------------------------------------------------------------


class FakeVidNav:
    def __init__(self, videos: list[dict] | None, can: bool = True) -> None:
        self.videos = videos
        self.can = can
        self.queries: list[str] = []

    def can_search(self) -> bool:
        return self.can

    async def search_videos(self, query: str, max_results: int = 20):
        self.queries.append(query)
        return self.videos

    async def close(self) -> None:
        return None


def discovery_with(vn: FakeVidNav) -> YouTubeChannelDiscovery:
    return YouTubeChannelDiscovery(vidnavigator=vn)  # type: ignore[arg-type]


def test_vidnavigator_alone_finds_a_channel_when_no_google_key_is_set():
    vn = FakeVidNav([video("UCaaa", "City of Tuscaloosa (TuscaloosaCity)")] * 3)
    d = discovery_with(vn)
    found = run(d.discover_channels("Tuscaloosa", "AL", skip_website_scrape=True, skip_handle_patterns=True))
    assert vn.queries == ["Tuscaloosa AL council meeting"]
    assert [c["channel_id"] for c in found] == ["UCaaa"]
    assert found[0]["discovery_method"] == "vidnavigator_search"
    assert found[0]["vidnavigator_hits"] == 3
    run(d.close())


def test_both_searches_run_at_once_and_a_shared_hit_is_kept_once(monkeypatch):
    vn = FakeVidNav([video("UCaaa", "City of Tuscaloosa"), video("UCbbb", "Tuscaloosa City Schools")])
    d = discovery_with(vn)
    monkeypatch.setattr(d, "api_key", yk.KEY_ENV)
    monkeypatch.setattr(type(d.key_pool), "has_keys", property(lambda self: True))
    started: list[str] = []
    release = asyncio.Event()

    async def fake_google(name, state):
        started.append("google")
        await release.wait()  # finishes only after VidNavigator has started: they overlap
        return [{"channel_url": "https://www.youtube.com/channel/UCaaa", "channel_id": "UCaaa",
                 "channel_title": "City of Tuscaloosa", "discovery_method": "youtube_api", "confidence": 0.95}]

    async def fake_vidnav(name, state, *, is_county):
        started.append("vidnav")
        release.set()
        return await ycd.YouTubeChannelDiscovery._search_vidnavigator(d, name, state, is_county=is_county)

    async def no_stats(ids, what):
        return {}

    monkeypatch.setattr(d, "_search_youtube_api", fake_google)
    monkeypatch.setattr(d, "_search_vidnavigator", fake_vidnav)
    monkeypatch.setattr(d, "_channel_stats", no_stats)
    found = run(d.discover_channels("Tuscaloosa", "AL", skip_website_scrape=True, skip_handle_patterns=True))
    assert started == ["google", "vidnav"]
    by_id = {c["channel_id"]: c for c in found}
    assert set(by_id) == {"UCaaa", "UCbbb"}
    # The loader ranks on discovery_method by equality, so a shared hit keeps its own method and is marked apart.
    assert by_id["UCaaa"]["discovery_method"] == "youtube_api"
    assert by_id["UCaaa"]["also_found_by_vidnavigator"] is True
    assert by_id["UCbbb"]["discovery_method"] == "vidnavigator_search"
    run(d.close())


def test_the_domain_search_and_vidnavigator_both_feed_candidates(monkeypatch):
    vn = FakeVidNav([video("UCbbb", "City of Tuscaloosa")])
    d = discovery_with(vn)
    monkeypatch.setattr(d, "api_key", yk.KEY_ENV)
    monkeypatch.setattr(type(d.key_pool), "has_keys", property(lambda self: True))

    async def domain(url):
        return [{"channel_url": "https://www.youtube.com/channel/UCaaa", "channel_id": "UCaaa",
                 "channel_title": "Tuscaloosa City", "discovery_method": "domain_search", "confidence": 0.98}]

    async def name(*_a):
        raise AssertionError("a place with a website gets only the domain search (#4686)")

    async def no_stats(ids, what):
        return {}

    monkeypatch.setattr(d, "_search_youtube_by_domain", domain)
    monkeypatch.setattr(d, "_search_youtube_api", name)
    monkeypatch.setattr(d, "_channel_stats", no_stats)
    found = run(d.discover_channels(
        "Tuscaloosa", "AL", homepage_url="https://www.tuscaloosa.com", skip_website_scrape=True,
        skip_handle_patterns=True,
    ))
    assert {c["channel_id"]: c["discovery_method"] for c in found} == {
        "UCaaa": "domain_search", "UCbbb": "vidnavigator_search",
    }
    run(d.close())


def test_a_hit_naming_another_government_is_dropped():
    vn = FakeVidNav([video("UCzzz", "City of Northport")])
    d = discovery_with(vn)
    found = run(d.discover_channels("Tuscaloosa", "AL", skip_website_scrape=True, skip_handle_patterns=True))
    assert found == []
    run(d.close())


def test_searches_spent_only_when_vidnavigator_cannot_search_either(monkeypatch):
    vn = FakeVidNav([], can=True)
    d = discovery_with(vn)
    monkeypatch.setattr(d, "api_key", yk.KEY_ENV)
    monkeypatch.setattr(type(d.key_pool), "has_keys", property(lambda self: True))
    monkeypatch.setattr(d.key_pool, "current_for_search", lambda: None)
    assert d.searches_spent() is False
    vn.can = False
    assert d.searches_spent() is True


def test_vidnavigator_is_skipped_once_the_website_gave_the_channel(monkeypatch):
    vn = FakeVidNav([video("UCbbb", "City of Tuscaloosa")])
    d = discovery_with(vn)

    async def site_channels(url):
        return ["https://www.youtube.com/@TuscaloosaCityAL"]

    async def exists(url, method):
        return {"channel_url": url, "channel_id": "UCaaa", "channel_title": "City of Tuscaloosa",
                "discovery_method": method}

    monkeypatch.setattr(d, "_scrape_website_for_channels", site_channels)
    monkeypatch.setattr(d, "_check_channel_exists", exists)
    run(d.discover_channels(
        "Tuscaloosa", "AL", homepage_url="https://www.tuscaloosa.com", skip_handle_patterns=True,
        is_own_channel=lambda c: c.get("channel_id") == "UCaaa",
    ))
    assert vn.queries == []
    run(d.close())


# -- #4922: a school district's own name is not "another body" ------------------------------------------------


def test_a_school_districts_own_name_is_not_another_body_4922():
    from scrapers.youtube import load_missing_county_channels as mod

    name = "Maricopa Unified School District"
    assert not mod._names_another_body("Maricopa Unified School District", name, "school_district")
    assert not mod._names_another_body("Winston County Schools", "Winston County School District", "school_district")
    assert not mod._names_another_body("Katy ISD", "Katy Independent School District", "school_district")
    # Still another body: a sheriff, a newsroom, or a school district's name on a city's channel.
    assert mod._names_another_body("Maricopa County Sheriff", name, "school_district")
    assert mod._names_another_body("Maricopa News", name, "school_district")
    assert mod._names_another_body("Maricopa Unified School District", "Maricopa", "municipality")


def test_the_gate_keeps_a_school_districts_own_channel_with_its_state_4922():
    from scrapers.youtube.load_missing_county_channels import (
        _searched_channel_rejection,
    )

    def verdict(title: str, description: str):
        return _searched_channel_rejection(
            {"channel_title": title, "channel_url": "https://www.youtube.com/channel/UCx",
             "channel_description": description, "discovery_method": "vidnavigator_search"},
            jurisdiction_name="Maricopa Unified School District", jurisdiction_type="school_district",
            state_code="AZ", website_url="",
        )

    assert verdict("Maricopa Unified School District", "Official channel of Maricopa Unified School District, Arizona") is None
    assert verdict("Maricopa High School Football", "Arizona") is not None
    assert verdict("Phoenix Union High School District", "Arizona") is not None


# -- #4927: "<place> Schools" and "<place> Board of Education" name the district ----


def test_the_gate_keeps_school_board_titles_that_name_the_place_4927():
    from scrapers.youtube.load_missing_county_channels import (
        _searched_channel_rejection,
        _title_names_school_district_board,
    )

    def verdict(title: str, description: str, *, name: str, state: str, website: str = ""):
        return _searched_channel_rejection(
            {"channel_title": title, "channel_url": "https://www.youtube.com/channel/UCx",
             "channel_description": description, "discovery_method": "vidnavigator_search"},
            jurisdiction_name=name, jurisdiction_type="school_district",
            state_code=state, website_url=website,
        )

    winston = "Winston County School District"
    valdez = "Valdez City School District"
    maricopa = "Maricopa Unified School District"

    assert _title_names_school_district_board("Winston County Schools", winston)
    assert _title_names_school_district_board("Winston County Public Schools", winston)
    assert _title_names_school_district_board("Winston County Board of Education", winston)
    assert _title_names_school_district_board("Valdez City Schools", valdez)

    assert verdict("Winston County Schools", "Winston County, Alabama", name=winston, state="AL") is None
    assert verdict("Valdez City Schools", "Valdez, Alaska", name=valdez, state="AK") is None
    assert verdict(
        "Winston County Board of Education", "Winston County, Alabama", name=winston, state="AL"
    ) is None
    assert verdict(
        "Winston County Public Schools",
        "Meetings at www.winstonk12.org",
        name=winston,
        state="AL",
        website="https://www.winstonk12.org",
    ) is None

    # Same evidence rule as today: the short name still needs the state or the website.
    assert verdict("Winston County Schools", "", name=winston, state="AL") == (
        "rejected_search_gate",
        "nothing_ties_it_to_the_state_or_website",
    )

    assert verdict("Maricopa High School Football", "Arizona", name=maricopa, state="AZ") is not None
    assert verdict("Phoenix Union High School District", "Arizona", name=maricopa, state="AZ") is not None
    assert verdict("Maricopa County Sheriff", "Arizona", name=maricopa, state="AZ") is not None
    assert verdict("Maricopa News", "Arizona", name=maricopa, state="AZ") is not None
    assert verdict("City of Valdez, Alaska", "Valdez, Alaska", name=valdez, state="AK") is not None
