"""#3563: YouTube key rotation with a loud, shared quota set-aside; survey links resolved with cheap list calls;
5-video / 30-day loads; 60-day recheck; launch set first. No network: every HTTP call is mocked."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from loguru import logger
from scrapers.youtube import youtube_api_keys as yk
from scrapers.youtube.youtube_api_keys import (
    YouTubeKeyPool,
    is_quota_error,
    next_quota_reset,
)

QUOTA_BODY = {
    "error": {
        "code": 403,
        "message": "The request cannot be completed because you have exceeded your quota.",
        "errors": [{"reason": "quotaExceeded", "domain": "youtube.quota"}],
    }
}


@pytest.fixture(autouse=True)
def isolated_keys(monkeypatch, tmp_path):
    """No real key and no real state file reach a test."""
    for name in [yk.KEY_ENV] + [f"{yk.KEY_ENV}_{i}" for i in range(1, yk.MAX_NUMBERED_KEYS + 1)]:
        monkeypatch.delenv(name, raising=False)
    state = tmp_path / "youtube_api_key_state.json"
    monkeypatch.setenv(yk.STATE_FILE_ENV, str(state))
    monkeypatch.setattr(yk, "_DEFAULT_POOL", None)
    return state


@pytest.fixture
def errors():
    seen: list[str] = []
    sink = logger.add(lambda m: seen.append(m.record["message"]), level="ERROR")
    yield seen
    logger.remove(sink)


# -- key pool ------------------------------------------------------------------------------------------------
def test_resolve_merges_plain_and_numbered_keys_without_repeats():
    env = {"YOUTUBE_API_KEY": "k0", "YOUTUBE_API_KEY_1": "k1", "YOUTUBE_API_KEY_2": "k0", "YOUTUBE_API_KEY_3": " k3 "}
    assert yk.resolve_youtube_api_keys(env) == ["k0", "k1", "k3"]
    assert [n for n, _ in yk.resolve_youtube_api_key_entries(env)] == [
        "YOUTUBE_API_KEY", "YOUTUBE_API_KEY_1", "YOUTUBE_API_KEY_3",
    ]
    assert yk.resolve_youtube_api_keys({"YOUTUBE_API_KEY_2": "only"}) == ["only"]


def test_next_quota_reset_is_midnight_pacific():
    # 2026-12-14 20:00 UTC = 12:00 PST, so the reset is 2026-12-15 00:00 PST = 08:00 UTC.
    assert next_quota_reset(datetime(2026, 12, 14, 20, 0, tzinfo=UTC)) == datetime(
        2026, 12, 15, 8, 0, tzinfo=UTC
    )
    # Summer (PDT): reset at 07:00 UTC.
    assert next_quota_reset(datetime(2026, 7, 1, 6, 59, tzinfo=UTC)) == datetime(
        2026, 7, 1, 7, 0, tzinfo=UTC
    )


def test_is_quota_error_reads_bodies_strings_and_ignores_other_errors():
    assert is_quota_error(QUOTA_BODY)
    assert is_quota_error({"error": {"errors": [{"reason": "dailyLimitExceeded"}]}})
    assert not is_quota_error({"error": {"errors": [{"reason": "keyInvalid"}]}})
    assert not is_quota_error({"items": []})
    assert is_quota_error(Exception('<HttpError 403 "quotaExceeded">'))
    assert not is_quota_error(None)


def test_pool_rotates_sets_aside_until_reset_and_shares_the_state_file(isolated_keys, errors):
    now = [datetime(2026, 12, 14, 20, 0, tzinfo=UTC)]
    entries = [("YOUTUBE_API_KEY", "a"), ("YOUTUBE_API_KEY_1", "b")]
    pool = YouTubeKeyPool(entries, state_file=isolated_keys, clock=lambda: now[0])
    assert pool.current() == "a"
    assert pool.mark_exhausted("a") == "b"
    assert pool.current() == "b"
    # The loud line names the variable, never the key.
    assert any("QUOTA EXCEEDED on YOUTUBE_API_KEY " in e for e in errors)
    assert not any(" a " in e or "'a'" in e for e in errors)
    # A second process (another pool on the same file) skips the set-aside key too; the file holds names only.
    other = YouTubeKeyPool(entries, state_file=isolated_keys, clock=lambda: now[0])
    assert other.current() == "b"
    saved = json.loads(isolated_keys.read_text())
    assert list(saved["set_aside_until"]) == ["YOUTUBE_API_KEY"]
    assert "a" not in isolated_keys.read_text().replace("set_aside_until", "")
    # All out: loud, and every skipped call is counted and logged.
    assert pool.mark_exhausted("b") is None
    assert pool.current() is None
    assert any("ALL 2 YouTube API key(s) are out of quota" in e for e in errors)
    pool.note_skipped("name search Foo, AL")
    assert pool.skipped_calls == 1
    assert any("SKIPPED" in e and "Foo, AL" in e for e in errors)
    # After midnight Pacific both keys come back.
    now[0] = now[0] + timedelta(hours=13)
    assert pool.current() == "a"


def test_from_env_puts_the_preferred_key_first_and_keeps_an_unknown_key_alone(monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "a")
    monkeypatch.setenv("YOUTUBE_API_KEY_1", "b")
    assert YouTubeKeyPool.from_env(preferred="b").current() == "b"
    assert YouTubeKeyPool.from_env().size == 2
    solo = YouTubeKeyPool.from_env(preferred="zzz")
    assert solo.size == 1 and solo.current() == "zzz"


# -- Discover search -----------------------------------------------------------------------------------------
class _Resp:
    def __init__(self, body: dict[str, Any], status: int = 200) -> None:
        self._body = body
        self.status_code = status
        self.text = json.dumps(body)

    def json(self) -> dict[str, Any]:
        return self._body


def test_discovery_search_rotates_on_quota_and_batches_channel_stats(monkeypatch, errors):
    from scrapers.youtube import youtube_channel_discovery as ycd

    monkeypatch.setenv("YOUTUBE_API_KEY", "key-a")
    monkeypatch.setenv("YOUTUBE_API_KEY_2", "key-b")
    calls: list[tuple[str, dict[str, Any]]] = []

    async def fake_get(_client, url, params=None, **_kw):
        calls.append((url, dict(params or {})))
        if url.endswith("/search"):
            if params["key"] == "key-a":
                return _Resp(QUOTA_BODY, 403)
            return _Resp({"items": [
                {"id": {"channelId": "UCaaaaaaaaaaaaaaaaaaaaaa"}, "snippet": {"title": "City of Foo"}},
                {"id": {"channelId": "UCbbbbbbbbbbbbbbbbbbbbbb"}, "snippet": {"title": "Foo TV"}},
            ]})
        assert url.endswith("/channels")
        return _Resp({"items": [
            {"id": cid, "statistics": {"videoCount": "7"}, "snippet": {"description": ""}}
            for cid in params["id"].split(",")
        ]})

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)

    async def run():
        async with ycd.YouTubeChannelDiscovery() as d:
            return await d._search_youtube_api("Foo", "AL")

    found = asyncio.run(run())
    assert [c["channel_id"] for c in found] == ["UCaaaaaaaaaaaaaaaaaaaaaa", "UCbbbbbbbbbbbbbbbbbbbbbb"]
    assert [c["video_count"] for c in found] == [7, 7]
    keys = [p["key"] for _, p in calls]
    assert keys == ["key-a", "key-b", "key-b"]  # quota on a, search retried on b, ONE channels.list for both hits
    assert any("QUOTA EXCEEDED on YOUTUBE_API_KEY " in e for e in errors)


def test_discovery_search_with_every_key_out_is_logged_as_skipped_not_empty(monkeypatch, errors):
    from scrapers.youtube import youtube_channel_discovery as ycd

    monkeypatch.setenv("YOUTUBE_API_KEY", "key-a")

    async def fake_get(_client, url, params=None, **_kw):
        return _Resp(QUOTA_BODY, 403)

    monkeypatch.setattr(ycd, "async_get_with_vpn_bypass", fake_get)

    async def run():
        async with ycd.YouTubeChannelDiscovery() as d:
            first = await d._search_youtube_api("Foo", "AL")
            second = await d._search_youtube_by_domain("https://www.foo.gov")
            return first, second, d.api_calls_skipped

    first, second, skipped = asyncio.run(run())
    assert first == [] and second == []
    assert skipped == 2  # the second search is skipped silently, after the one loud line (#3689)
    assert sum("call SKIPPED" in e for e in errors) == 1
    assert any("name search Foo, AL" in e for e in errors)


# -- loader (googleapiclient) --------------------------------------------------------------------------------
class _HttpResp(dict):
    def __init__(self, status: int) -> None:
        super().__init__(status=str(status))
        self.status = status
        self.reason = "Forbidden"


def _quota_http_error():
    from googleapiclient.errors import HttpError

    return HttpError(_HttpResp(403), json.dumps(QUOTA_BODY).encode())


class _Req:
    def __init__(self, fn):
        self._fn = fn

    def execute(self):
        return self._fn()


class FakeYouTube:
    """channels / playlistItems / videos / search, recording each call; ``quota`` raises on every call."""

    def __init__(self, key: str, *, quota: bool, uploads: list[tuple[str, str]], log: list[str]) -> None:
        self.key, self.quota, self.uploads, self.log = key, quota, uploads, log

    def _call(self, name: str, result):
        def run():
            self.log.append(f"{self.key}:{name}")
            if self.quota:
                raise _quota_http_error()
            return result()
        return _Req(run)

    def channels(self):
        return type("C", (), {"list": lambda _s, **kw: self._call("channels", lambda: {
            "items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UUx"}}}]})})()

    def playlistItems(self):
        def page(**kw):
            token = kw.get("pageToken") or 0
            items = self.uploads[int(token):int(token) + kw["maxResults"]]
            nxt = int(token) + kw["maxResults"]
            body = {"items": [{"snippet": {"publishedAt": ts, "resourceId": {"videoId": vid}}} for vid, ts in items]}
            if nxt < len(self.uploads):
                body["nextPageToken"] = str(nxt)
            return self._call("playlistItems", lambda: body)
        return type("P", (), {"list": lambda _s, **kw: page(**kw)})()

    def videos(self):
        def lst(**kw):
            ids = kw["id"].split(",")
            return self._call(f"videos[{len(ids)}]", lambda: {"items": [
                {"id": vid, "snippet": {"title": f"Council {vid}", "publishedAt": "2026-12-01T00:00:00Z",
                                        "channelId": "UCx", "channelTitle": "Foo"},
                 "contentDetails": {"duration": "PT1H"}, "statistics": {}}
                for vid in ids]})
        return type("V", (), {"list": lambda _s, **kw: lst(**kw)})()

    def search(self):
        return type("S", (), {"list": lambda _s, **kw: self._call("search", lambda: {"items": []})})()


def _scraper(monkeypatch, tmp_path, uploads, quota_keys=()):
    from scrapers.youtube import scrape_youtube_channels as syc

    log: list[str] = []
    monkeypatch.chdir(tmp_path)  # the scraper makes data/cache/localview under the working directory
    monkeypatch.setattr(
        syc, "build",
        lambda *_a, developerKey: FakeYouTube(developerKey, quota=developerKey in quota_keys, uploads=uploads, log=log),
    )
    monkeypatch.setattr(syc.time, "sleep", lambda *_a: None)
    return syc.MunicipalYouTubeScraper(api_key=None), log


def test_loader_rotates_to_the_next_key_on_quota(monkeypatch, tmp_path, errors):
    monkeypatch.setenv("YOUTUBE_API_KEY", "key-a")
    monkeypatch.setenv("YOUTUBE_API_KEY_1", "key-b")
    uploads = [(f"v{i:010d}", "2026-12-10T00:00:00Z") for i in range(3)]
    scraper, log = _scraper(monkeypatch, tmp_path, uploads, quota_keys={"key-a"})
    cutoff = datetime(2026, 11, 14, tzinfo=UTC)
    videos = scraper.get_channel_videos("UCx", max_results=5, published_after=cutoff)
    assert [v["video_id"] for v in videos] == [vid for vid, _ in uploads]
    assert log[0] == "key-a:channels" and log[1] == "key-b:channels"
    assert not scraper.use_ytdlp_fallback
    assert any("QUOTA EXCEEDED on YOUTUBE_API_KEY " in e for e in errors)


def test_loader_lists_five_recent_videos_with_one_videos_call_and_stops_at_the_cutoff(monkeypatch, tmp_path):
    monkeypatch.setenv("YOUTUBE_API_KEY", "key-a")
    recent = [(f"r{i:010d}", "2026-12-10T00:00:00Z") for i in range(3)]
    old = [(f"o{i:010d}", "2025-01-01T00:00:00Z") for i in range(200)]
    scraper, log = _scraper(monkeypatch, tmp_path, recent + old)
    cutoff = datetime(2026, 11, 14, tzinfo=UTC)
    videos = scraper.get_channel_videos("UCx", max_results=5, published_after=cutoff)
    assert [v["video_id"] for v in videos] == [vid for vid, _ in recent]
    # One uploads page, one batched videos.list, no paging into the old uploads and no 100-unit live search.
    assert log == ["key-a:channels", "key-a:playlistItems", "key-a:videos[3]"]


# -- survey links ------------------------------------------------------------------------------------------
def test_parse_youtube_link_kinds():
    from scrapers.youtube.resolve_survey_youtube_links import (
        LinkRef,
        parse_youtube_link,
    )

    cid = "UC" + "a" * 22
    assert parse_youtube_link(f"https://www.youtube.com/channel/{cid}/videos") == LinkRef("channel", cid)
    assert parse_youtube_link(f"https://www.youtube.com/live_stream?channel={cid}") == LinkRef("channel", cid)
    assert parse_youtube_link("https://www.youtube.com/@IowaCountySupervisors") == LinkRef("handle", "IowaCountySupervisors")
    assert parse_youtube_link("https://youtube.com/c/CityofFoo") == LinkRef("custom", "CityofFoo")
    assert parse_youtube_link("https://www.youtube.com/user/foocounty") == LinkRef("user", "foocounty")
    assert parse_youtube_link("https://www.youtube.com/watch?v=EzKImzjwGyM") == LinkRef("video", "EzKImzjwGyM")
    assert parse_youtube_link("https://youtu.be/EzKImzjwGyM?t=3") == LinkRef("video", "EzKImzjwGyM")
    assert parse_youtube_link("https://www.youtube-nocookie.com/embed/EzKImzjwGyM") == LinkRef("video", "EzKImzjwGyM")
    assert parse_youtube_link("https://www.youtube.com/playlist?list=PLabcdefghijklmno") == LinkRef(
        "playlist", "PLabcdefghijklmno"
    )
    assert parse_youtube_link("https://www.youtube.com/channel/UCrJKdr6hbLn1") is None  # truncated id
    assert parse_youtube_link("https://www.youtube.com/") is None
    assert parse_youtube_link("https://vimeo.com/123") is None


def test_found_on_government_site():
    from scrapers.youtube.resolve_survey_youtube_links import (
        found_on_government_site as ok,
    )

    assert ok("https://www.foocounty.org/meetings", "https://foocounty.org")
    assert ok("https://agendas.foocounty.org/x", "https://www.foocounty.org")
    assert ok("https://www.in.gov/counties/grant/", "")
    assert ok("https://townoffoo.ny.us/videos", "https://other.example")
    assert not ok("https://www.someshop.us/videos", "https://foocounty.org")  # a .us business, not a government
    assert not ok("https://www.yahoo.com/entertainment/movies/article/x.html", "https://foocounty.org")
    assert not ok("", "https://foocounty.org")


def _link(url, jid="foo_0100001", name="Foo", jtype="municipality", found_on="https://foo.gov/videos", launch=True):
    from scrapers.youtube.resolve_survey_youtube_links import SurveyLink

    return SurveyLink(jid, "AL", jtype, name, url, found_on, "https://foo.gov", launch)


def _channel(cid, title, videos="10"):
    return {"id": cid, "snippet": {"title": title}, "statistics": {"videoCount": videos}}


def test_choose_candidates_keeps_the_checks_and_prefers_a_direct_channel_link():
    from scrapers.youtube.resolve_survey_youtube_links import (
        choose_candidates,
    )

    direct, embedded, junk, other, stranger = ("UC" + c * 22 for c in "abcde")
    links = [
        _link(f"https://www.youtube.com/channel/{direct}"),
        _link("https://www.youtube.com/watch?v=AAAAAAAAAAA"),  # City of Foo's own video
        # Bar: junk channel, one naming another government, and an embedded stranger's video
        _link(f"https://www.youtube.com/channel/{junk}", jid="bar_0100002", name="Bar"),
        _link(f"https://www.youtube.com/channel/{other}", jid="bar_0100002", name="Bar"),
        _link("https://www.youtube.com/watch?v=BBBBBBBBBBB", jid="bar_0100002", name="Bar"),
        # Baz: a link found off the government's site
        _link(f"https://www.youtube.com/channel/{direct}", jid="baz_0100003", name="Baz",
              found_on="https://www.yahoo.com/entertainment/x"),
    ]
    resolved = {
        ("channel", direct): direct, ("video", "AAAAAAAAAAA"): embedded, ("channel", junk): junk,
        ("channel", other): other, ("video", "BBBBBBBBBBB"): stranger,
    }
    channels = {
        direct: _channel(direct, "Foo Government TV", "3"),
        embedded: _channel(embedded, "City of Foo", "300"),
        junk: _channel(junk, "Bar Hunting Videos"),
        other: _channel(other, "City of Montgomery"),
        stranger: _channel(stranger, "Cooking With Pat"),
    }
    rows, rejects = choose_candidates(links, resolved, channels, flags={junk: "Flagged as junk"})
    assert [(r["jurisdiction_id"], r["channel_id"]) for r in rows] == [("foo_0100001", direct)]
    row = rows[0]
    assert row["discovery_method"] == "survey_link" and row["source_priority"] == "scraped_official_website"
    assert row["jurisdiction_type"] == "municipality" and row["confidence"] == 0.9
    assert rejects["junk_gate"] == 1
    assert rejects["names_other_government"] == 1
    assert rejects["video_channel_not_named"] == 1
    assert rejects["found_off_government_site"] == 1
    assert rejects["jurisdiction_no_channel"] == 2


def _api_transport(log: list[tuple[str, dict[str, list[str]]]], quota_keys=()):
    def handler(request: httpx.Request) -> httpx.Response:
        q = parse_qs(urlparse(str(request.url)).query)
        endpoint = request.url.path.rsplit("/", 1)[-1]
        log.append((endpoint, q))
        if q["key"][0] in quota_keys:
            return httpx.Response(403, json=QUOTA_BODY)
        if endpoint == "videos":
            return httpx.Response(200, json={"items": [
                {"id": v, "snippet": {"channelId": "UC" + "f" * 22}} for v in q["id"][0].split(",")]})
        if endpoint == "playlists":
            return httpx.Response(200, json={"items": []})
        if endpoint == "channels" and "forHandle" in q:
            return httpx.Response(200, json={"items": [{"id": "UC" + "h" * 22}]})
        if endpoint == "channels":
            return httpx.Response(200, json={"items": [
                _channel(c, "City of Foo") for c in q["id"][0].split(",")]})
        return httpx.Response(404, json={"error": {"code": 404, "errors": [{"reason": "notFound"}]}})
    return httpx.MockTransport(handler)


def test_list_client_batches_fifty_ids_per_call_and_rotates_keys(tmp_path, errors):
    from scrapers.youtube.resolve_survey_youtube_links import YouTubeListClient, resolve

    pool = YouTubeKeyPool([("YOUTUBE_API_KEY", "ka"), ("YOUTUBE_API_KEY_1", "kb")], state_file=tmp_path / "s.json")
    log: list[tuple[str, dict[str, list[str]]]] = []
    api = YouTubeListClient(pool, httpx.Client(transport=_api_transport(log, quota_keys={"ka"})), delay_seconds=0)
    links = [_link(f"https://www.youtube.com/watch?v=V{i:010d}", jid=f"foo_{i}") for i in range(120)]
    links.append(_link("https://www.youtube.com/@CityOfFoo", jid="foo_handle"))
    rows, _ = resolve(links, api, lambda ids: {})
    assert len(rows) == 121
    calls = [(e, q["key"][0], len(q.get("id", [""])[0].split(","))) for e, q in log]
    # first call hits the quota on ka; then 3 videos.list (50+50+20), 1 forHandle, 1 channels.list for 2 channels
    assert calls[0] == ("videos", "ka", 50)
    assert [c for c in calls[1:] if c[0] == "videos"] == [("videos", "kb", 50), ("videos", "kb", 50), ("videos", "kb", 20)]
    assert sum(1 for e, q in log if e == "channels" and "forHandle" in q) == 1
    assert [c for c, q in zip(calls, log) if c[0] == "channels" and "forHandle" not in q[1]] == [("channels", "kb", 2)]
    assert not any(e == "search" for e, _ in log)  # never the 100-unit search
    assert api.units == len(log) - 1
    assert any("QUOTA EXCEEDED on YOUTUBE_API_KEY " in e for e in errors)


def test_estimate_units_is_far_below_search():
    from scrapers.youtube.resolve_survey_youtube_links import estimate_units

    plan = {"video": {f"v{i}" for i in range(100)}, "channel": {f"c{i}" for i in range(60)}, "handle": {"h"}}
    assert estimate_units(plan) == 2 + 1 + 4  # 2 videos.list, 1 forHandle, ceil(161/50) channels.list


def test_survey_links_sql_filters_unchanneled_places_and_orders_launch_first():
    from scrapers.youtube.resolve_survey_youtube_links import survey_links_sql

    sql = survey_links_sql(with_states=True, launch_only=False, launch_first=True)
    assert "s.platform = 'youtube'" in sql
    assert "intermediate.int_events_channels" in sql and "bronze.bronze_event_youtube" in sql
    assert "ORDER BY is_launch DESC" in sql and "s.state_code = ANY(%(states)s)" in sql
    only = survey_links_sql(with_states=False, launch_only=True, launch_first=False)
    assert "population, 0) >= %(launch_pop)s" in only and "ORDER BY m.state_code" in only


# -- Discover CLI defaults and launch order -----------------------------------------------------------------
def test_discover_defaults_recheck_60_days_and_loads_20_videos_from_45_days(monkeypatch, tmp_path):
    from scrapers.youtube import load_channel_candidates_to_catalog as catalog
    from scrapers.youtube import load_missing_county_channels as lmc
    from scrapers.youtube import load_youtube_for_jurisdiction as lyj

    assert lmc.DEFAULT_RECHECK_AFTER_DAYS == 60
    assert (lmc.DEFAULT_MAX_VIDEOS, lmc.DEFAULT_DAYS) == (20, 45)
    assert (catalog.DEFAULT_MAX_VIDEOS, catalog.DEFAULT_DAYS) == (20, 45)
    assert (lyj.DEFAULT_MAX_VIDEOS, lyj.DEFAULT_DAYS) == (20, 45)

    seen: list[list[str]] = []
    csv_path = tmp_path / "c.csv"
    csv_path.write_text("jurisdiction_id\n")
    monkeypatch.setattr(lmc.subprocess, "run", lambda argv, cwd=None, check=False: seen.append(argv) or type("R", (), {"returncode": 0})())
    assert lmc.load_candidates_for_state(csv_path, "AL", python="py") == 0
    argv = seen[0]
    assert argv[argv.index("--max-videos") + 1] == "20"
    assert argv[argv.index("--days") + 1] == "45"


def test_catalog_loader_forwards_days_to_each_jurisdiction_load(monkeypatch, tmp_path):
    import sys

    from scrapers.youtube import load_channel_candidates_to_catalog as catalog

    csv_path = tmp_path / "c.csv"
    csv_path.write_text("jurisdiction_id,county_name,channel_id\nfoo_1,Foo,UCx\n")
    cmds: list[list[str]] = []
    monkeypatch.setattr(catalog.subprocess, "run", lambda cmd: cmds.append(cmd) or type("R", (), {"returncode": 0})())
    monkeypatch.setattr(sys, "argv", ["x", "--input", str(csv_path), "--state", "AL"])
    assert catalog.main() == 0
    assert cmds[0][cmds[0].index("--days") + 1] == "45"
    assert cmds[0][cmds[0].index("--max-videos") + 1] == "20"


def test_missing_sql_launch_filters():
    from scrapers.youtube import load_missing_county_channels as lmc

    plain = lmc.missing_jurisdictions_sql(entity="counties", with_cohort=False, recheck_after_days=60)
    # public.jurisdictions is joined for the population order (#4586), but no launch filter applies.
    assert "launch_pop" not in plain and "p.population DESC NULLS LAST" in plain
    only = lmc.missing_jurisdictions_sql(entity="municipalities", with_cohort=False, recheck_after_days=60, launch="only")
    assert "LEFT JOIN public.jurisdictions p ON p.jurisdiction_id = j.jurisdiction_id" in only
    assert "AND (COALESCE(p.is_government, false) AND (p.jurisdiction_type = 'county'" in only
    rest = lmc.missing_jurisdictions_sql(entity="counties", with_cohort=False, recheck_after_days=60, launch="exclude")
    assert "AND NOT COALESCE((COALESCE(p.is_government" in rest
    with pytest.raises(ValueError):
        lmc.missing_jurisdictions_sql(entity="counties", with_cohort=False, recheck_after_days=60, launch="first")


def test_run_plan_puts_the_launch_set_first_across_all_states():
    from scrapers.youtube.load_missing_county_channels import run_plan

    assert run_plan(["AL", "AK"]) == [(None, "AL"), (None, "AK")]
    assert run_plan(["AL", "AK"], order="launch-first") == [
        ("only", "AL"), ("only", "AK"), ("exclude", "AL"), ("exclude", "AK"),
    ]
    assert run_plan(["AL", "AK"], order="launch-first", launch_only=True) == [("only", "AL"), ("only", "AK")]


def test_discover_one_state_passes_launch_filter_and_days(monkeypatch, tmp_path):
    from scrapers.youtube import load_missing_county_channels as lmc

    fetched: list[dict[str, Any]] = []
    monkeypatch.setattr(lmc, "fetch_missing_jurisdictions", lambda *_a, **kw: fetched.append(kw) or [])
    assert lmc.discover_one_state(
        "AL", "postgresql://x", output=str(tmp_path / "o.csv"), multi=False, skip_homepage_scrape=True,
        launch="only", launch_min_population=10_000,
    ) == 0
    assert {kw["launch"] for kw in fetched} == {"only"}
    assert {kw["recheck_after_days"] for kw in fetched} == {60}


def test_state_file_default_is_under_data_cache(monkeypatch):
    monkeypatch.delenv(yk.STATE_FILE_ENV, raising=False)
    path = yk._default_state_file()
    assert path.parts[-3:] == ("data", "cache", "youtube_api_key_state.json")
    assert isinstance(path, Path)


def test_discover_leaves_a_place_unstamped_when_its_api_search_was_skipped_for_quota(monkeypatch):
    from scrapers.youtube import load_missing_county_channels as lmc

    class FakeDiscovery:
        def __init__(self):
            self.api_calls_skipped = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def discover_channels(self, **kw):
            name = kw["city_name"] or kw["county_name"]
            if name == "Skipped":
                self.api_calls_skipped += 1  # every key out: the search never ran
            return []

    monkeypatch.setattr(lmc, "YouTubeChannelDiscovery", FakeDiscovery)
    rows = [
        {"jurisdiction_id": f"{n.lower()}_1", "geoid": n, "county_name": n, "jurisdiction_type": "municipality",
         "website_url": "", "scraped_youtube_channels": []}
        for n in ("Searched", "Skipped")
    ]
    stamped: list[str] = []
    asyncio.run(lmc.discover_channels(rows, "AL", skip_homepage_scrape=True, on_checked=lambda r: stamped.append(r["geoid"])))
    assert stamped == ["Searched"]
