"""Offline unit tests for scrapers.meeting_pages.find (#4446)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from core_lib.http import USER_AGENT

from scrapers.meeting_pages.find import (
    TABLE,
    CandidateSite,
    FoundMeetingPage,
    MeetingPageFinder,
    PoliteHostFetcher,
    SiteResult,
    _candidate_sql,
    _parse_states,
    build_parser,
    build_summary,
    classify_fetched_page,
    classify_found_link,
    extract_candidate_links,
    is_login_wall,
    load_candidates,
    parse_robots_crawl_delay,
    run_find,
    upsert_findings,
)

FIXED_NOW = datetime(2026, 12, 18, 12, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class MockCursor:
    def __init__(self, fetchone_val: Any = None, fetchall_val: list[Any] | None = None) -> None:
        self.executed: list[tuple[str, Any]] = []
        self.executemany_calls: list[tuple[str, list[Any]]] = []
        self._fetchone = fetchone_val
        self._fetchall = fetchall_val or []

    def __enter__(self) -> MockCursor:
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))

    def executemany(self, sql: str, values: list[Any]) -> None:
        self.executemany_calls.append((sql, values))

    def fetchone(self) -> Any:
        return self._fetchone

    def fetchall(self) -> list[Any]:
        return self._fetchall


class MockConn:
    def __init__(self, cursor: MockCursor) -> None:
        self._cursor = cursor
        self.commits = 0

    def cursor(self) -> MockCursor:
        return self._cursor

    def commit(self) -> None:
        self.commits += 1


# ---------------------------------------------------------------------------
# Link filtering & classification
# ---------------------------------------------------------------------------


def test_extract_candidate_links_filters_and_ranks():
    site_url = "https://city.gov/"
    html = """
    <html>
      <head>
        <link rel="alternate" type="text/calendar" href="/events/feed.ics" />
      </head>
      <body>
        <a href="/about-us">About Us</a>
        <a href="/board">Boards</a>
        <a href="/council">City Council</a>
        <a href="/commission">Planning Commission</a>
        <a href="/public-hearing">Public Hearing</a>
        <a href="/calendar">Meeting Calendar</a>
        <a href="/meetings">Meetings</a>
        <a href="/minutes">Minutes Archive</a>
        <a href="/agendas">Agendas</a>
        <a href="/files/minutes-2026-12-01.pdf">Minutes PDF</a>
        <a href="/news/read-in-10-minutes">Read in 10 minutes</a>
        <a href="https://othercity.gov/agendas">Neighboring City Agendas</a>
        <a href="mailto:clerk@city.gov">Email Clerk</a>
        <a href="https://city.legistar.com/Calendar.aspx">Legistar</a>
        <a href="https://city.granicus.com/ViewPublisher.php?view_id=1">Granicus</a>
        <a href="/meetings/subscribe.ics">Subscribe iCal</a>
        <a href="webcal://city.gov/calendar/council.ics">Webcal Feed</a>
      </body>
    </html>
    """
    direct, follow = extract_candidate_links(html, site_url, site_url)
    direct_map = {url: (kind, platform) for kind, url, platform in direct}

    assert direct_map["https://city.legistar.com/"] == ("platform", "legistar")
    assert direct_map["https://city.granicus.com/"] == ("platform", "granicus")
    assert direct_map["https://city.gov/events/feed.ics"] == ("ical", None)
    assert direct_map["https://city.gov/meetings/subscribe.ics"] == ("ical", None)
    assert direct_map["https://city.gov/calendar/council.ics"] == ("ical", None)

    follow_urls = [url for _score, url in follow]
    assert "https://city.gov/agendas" in follow_urls
    assert "https://city.gov/minutes" in follow_urls
    assert "https://city.gov/meetings" in follow_urls
    assert "https://city.gov/calendar" in follow_urls
    assert "https://city.gov/council" in follow_urls
    assert "https://city.gov/commission" in follow_urls
    assert "https://city.gov/board" in follow_urls
    assert "https://city.gov/public-hearing" in follow_urls

    # Filtered out: irrelevant, PDFs, "10 minutes" idiom, external non-vendor, mailto, already-classified direct links
    assert "https://city.gov/about-us" not in follow_urls
    assert "https://city.gov/files/minutes-2026-12-01.pdf" not in follow_urls
    assert "https://city.gov/news/read-in-10-minutes" not in follow_urls
    assert "https://othercity.gov/agendas" not in follow_urls
    assert "https://city.gov/meetings/subscribe.ics" not in follow_urls
    # Higher-priority agenda/minutes links come before plain board links.
    assert follow_urls.index("https://city.gov/agendas") < follow_urls.index("https://city.gov/board")


def test_classify_found_link_platforms_and_avoids_same_host_false_positives():
    site = "https://springfield.gov/"
    assert classify_found_link("https://springfield.civicclerk.com/web/home.aspx", "Meetings", site_url=site) == (
        "platform",
        "civicclerk",
        "https://springfield.civicclerk.com/",
    )
    assert classify_found_link("https://springfield.gov/AgendaCenter/City-Council-2", "Agendas", site_url=site) == (
        "platform",
        "civicplus_agenda_center",
        "https://springfield.gov/AgendaCenter",
    )
    assert classify_found_link("https://public.powerdms.com/SpringfieldAL/tree", "Agendas", site_url=site) == (
        "platform",
        "powerdms",
        "https://public.powerdms.com/SpringfieldAL/tree",
    )
    assert classify_found_link("https://townhallstreams.com/towns/springfield", "Video", site_url=site) == (
        "platform",
        "townhallstreams",
        "https://townhallstreams.com/towns/springfield",
    )
    assert classify_found_link("https://springfield.gov/events?format=ical", "iCal", site_url=site) == (
        "ical",
        None,
        "https://springfield.gov/events?format=ical",
    )
    # Loose paths on the government's own host must not falsely classify as vendor platforms.
    assert classify_found_link("https://springfield.gov/videos/", "City Videos", site_url=site) is None
    assert classify_found_link("https://springfield.gov/portal/", "Resident Portal", site_url=site) is None
    # Login page on PowerDMS is ignored.
    assert classify_found_link("https://public.powerdms.com/login", "Login", site_url=site) is None
    # platform_detector fallback catches external vendor host patterns like calagenda / municode
    assert classify_found_link("https://example.municode.com/meeting_minutes", "Minutes", site_url=site) == (
        "platform",
        "municode",
        "https://example.municode.com/meeting_minutes",
    )


def test_classify_fetched_page_kinds_and_precedence():
    site = "https://oakland.gov/"

    agenda_html = """
    <html><body><h1>City Council Agendas</h1>
      <a href="/docs/2026-12-01-agenda.pdf">City Council Agenda December 1, 2026</a>
    </body></html>
    """
    assert classify_fetched_page(agenda_html, "https://oakland.gov/agendas", site) == ("agenda_list", None)

    minutes_html = """
    <html><body><h1>Council Minutes</h1>
      <a href="/docs/2026-11-15-minutes.pdf">City Council Minutes November 15, 2026</a>
    </body></html>
    """
    assert classify_fetched_page(minutes_html, "https://oakland.gov/minutes", site) == ("minutes_list", None)

    both_html = """
    <html><body><h1>Meetings</h1>
      <a href="/docs/2026-12-01-agenda.pdf">Agenda Dec 1, 2026</a>
      <a href="/docs/2026-11-15-minutes.pdf">Minutes Nov 15, 2026</a>
    </body></html>
    """
    # agenda_list takes precedence over minutes_list on a single (jurisdiction_id, url) row
    assert classify_fetched_page(both_html, "https://oakland.gov/meetings", site) == ("agenda_list", None)

    calendar_html = """
    <html><head><title>City Meeting Calendar</title></head>
      <body><h1>Upcoming Meetings Calendar</h1><p>First Tuesday of each month.</p></body>
    </html>
    """
    assert classify_fetched_page(calendar_html, "https://oakland.gov/calendar", site) == ("calendar", None)

    # Platform takes precedence over calendar even when URL is Calendar.aspx
    assert classify_fetched_page(calendar_html, "https://oakland.legistar.com/Calendar.aspx", site) == (
        "platform",
        "legistar",
    )

    # Ordinary homepage with no meeting documents and not a calendar
    assert classify_fetched_page("<html><title>Welcome</title><body>Hello</body></html>", site, site) is None


# ---------------------------------------------------------------------------
# Robots.txt, Crawl-delay, UA, rate limiting, and stop-host behaviour
# ---------------------------------------------------------------------------


def test_parse_robots_crawl_delay_supports_float_and_fallback():
    txt = """
    User-agent: *
    Disallow: /admin/
    Crawl-delay: 3.5

    User-agent: open-navigator
    Crawl-delay: 7
    """
    assert parse_robots_crawl_delay(txt, "open-navigator") == 7.0
    assert parse_robots_crawl_delay("User-agent: *\nCrawl-delay: 2.5\n", "open-navigator") == 2.5
    assert parse_robots_crawl_delay("User-agent: otherbot\nCrawl-delay: 9\n", "open-navigator") is None


def test_gov_robots_ignores_disallow_but_honours_crawl_delay_and_non_gov_respects_disallow():
    seen_urls: list[str] = []
    seen_uas: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        seen_uas.append(request.headers.get("User-Agent", ""))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\nCrawl-delay: 5\n")
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text="<html><head><title>Meeting Calendar</title></head><body><h1>Calendar</h1></body></html>",
        )

    clock = FakeClock()

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            fetcher = PoliteHostFetcher(client, min_interval=2.0, clock=clock, sleep=clock.sleep)
            # .gov host: Disallow ignored, Crawl-delay=5 honoured
            s1, p1 = await fetcher.fetch("https://town.gov/")
            s2, _ = await fetcher.fetch("https://town.gov/calendar")
            assert s1 == "ok" and isinstance(p1, httpx.Response)
            assert s2 == "ok"

            # state .us host: also treated as government host
            s_us, _ = await fetcher.fetch("https://co.example.va.us/meetings")
            assert s_us == "ok"

            # non-gov host: Disallow: / respected!
            s_org, reason = await fetcher.fetch("https://example-civic.org/")
            assert s_org == "robots_disallowed"
            assert "disallow" in str(reason).lower()

    asyncio.run(run())
    assert all(ua == USER_AGENT for ua in seen_uas)
    assert "https://example-civic.org/" not in seen_urls
    # Crawl-delay of 5s enforced between requests on town.gov
    assert any(s == pytest.approx(5.0) for s in clock.sleeps)


def test_gov_robots_403_does_not_stop_host_but_non_gov_403_does():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(403, text="Forbidden")
        return httpx.Response(200, headers={"content-type": "text/html"}, text="<html><body>OK</body></html>")

    clock = FakeClock()

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            fetcher = PoliteHostFetcher(client, min_interval=2.0, clock=clock, sleep=clock.sleep)
            s_gov, _ = await fetcher.fetch("https://city.gov/")
            assert s_gov == "ok"
            assert fetcher.blocked.get("city.gov") is None

            s_com, _ = await fetcher.fetch("https://example.com/")
            assert s_com == "http_403"
            assert fetcher.blocked.get("example.com") is not None

    asyncio.run(run())


@pytest.mark.parametrize("block_status", [403, 429])
def test_403_and_429_stop_host_immediately(block_status: int):
    requests_made: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests_made.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(block_status, text="Blocked")

    clock = FakeClock()

    async def run() -> tuple[list[SiteResult], dict[str, Any]]:
        candidates = [
            CandidateSite("j1", "https://blockedcity.gov/", population=10000),
            CandidateSite("j2", "https://blockedcity.gov/department", population=5000),
        ]
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await run_find(candidates, client=client, clock=clock, sleep=clock.sleep, now_fn=lambda: FIXED_NOW)

    results, summary = asyncio.run(run())
    expected_cat = f"http_{block_status}"
    assert [r.status for r in results] == [expected_cat, expected_cat]
    # Only robots.txt + first page requested; second jurisdiction on same host never fetched.
    assert requests_made == ["https://blockedcity.gov/robots.txt", "https://blockedcity.gov/"]
    assert summary["hosts_skipped"]["total"] == 1
    assert summary["hosts_skipped"]["by_reason"] == {expected_cat: 1}


def test_bot_check_and_login_wall_stop_host():
    cf_html = "<html><head><title>Just a moment...</title></head><body>_cf_chl_opt</body></html>"
    login_html = "<html><head><title>Sign In</title></head><body><form><input type='password' /></form></body></html>"
    # Full site page with password input inside a modal should NOT be flagged as a login wall.
    big_page = (
        "<html><body><input type='password' />"
        + "".join(f"<a href='/p{i}'>Link {i}</a>" for i in range(25))
        + "</body></html>"
    )
    assert is_login_wall(login_html) is True
    assert is_login_wall(big_page) is False

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.host == "cf-site.gov":
            return httpx.Response(200, headers={"content-type": "text/html"}, text=cf_html)
        if request.url.host == "login-site.gov":
            return httpx.Response(200, headers={"content-type": "text/html"}, text=login_html)
        return httpx.Response(200, headers={"content-type": "text/html"}, text=big_page)

    clock = FakeClock()

    async def run() -> tuple[list[SiteResult], dict[str, Any]]:
        candidates = [
            CandidateSite("c1", "https://cf-site.gov/"),
            CandidateSite("c2", "https://login-site.gov/"),
            CandidateSite("c3", "https://normal-site.gov/"),
        ]
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await run_find(candidates, client=client, clock=clock, sleep=clock.sleep, now_fn=lambda: FIXED_NOW)

    results, summary = asyncio.run(run())
    statuses = {r.jurisdiction_id: r.status for r in results}
    assert statuses == {"c1": "bot_check", "c2": "login_wall", "c3": "ok"}
    assert summary["hosts_skipped"]["by_reason"] == {"bot_check": 1, "login_wall": 1}


def test_max_pages_cap_and_per_host_interval():
    fetched_pages: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        fetched_pages.append(str(request.url))
        links = "".join(f"<a href='/meetings/page-{i}'>Meeting {i}</a>" for i in range(1, 20))
        return httpx.Response(200, headers={"content-type": "text/html"}, text=f"<html><body>{links}</body></html>")

    clock = FakeClock()

    async def run() -> SiteResult:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            fetcher = PoliteHostFetcher(client, min_interval=2.0, clock=clock, sleep=clock.sleep)
            finder = MeetingPageFinder(fetcher, max_pages=5, now_fn=lambda: FIXED_NOW)
            return await finder.crawl_site(CandidateSite("bigcity", "https://bigcity.gov/"))

    res = asyncio.run(run())
    assert res.status == "ok"
    assert res.pages_fetched == 5
    assert len(fetched_pages) == 5
    # 1 wait before homepage (after robots.txt) + 4 waits between subsequent pages = 5 sleeps of 2.0s
    assert len(clock.sleeps) == 5
    assert all(s == pytest.approx(2.0) for s in clock.sleeps)


# ---------------------------------------------------------------------------
# Summary ETA arithmetic & DB SQL / dry-run vs --apply
# ---------------------------------------------------------------------------


def test_build_summary_eta_arithmetic_and_edge_cases():
    results = [
        SiteResult(
            jurisdiction_id="j1",
            website_url="https://a.gov/",
            host="a.gov",
            status="ok",
            pages_fetched=4,
            found=[
                FoundMeetingPage("j1", "https://a.legistar.com/", "platform", "legistar", "https://a.gov/", FIXED_NOW),
                FoundMeetingPage("j1", "https://a.gov/cal.ics", "ical", None, "https://a.gov/", FIXED_NOW),
            ],
        ),
        SiteResult(
            jurisdiction_id="j2",
            website_url="https://b.gov/",
            host="b.gov",
            status="http_403",
            reason="http_403",
            pages_fetched=0,
        ),
    ]
    # 2 sites attempted in 72 seconds => 100 sites/hour => 2400 sites/day.
    # Remaining = 1202 - 2 = 1200 => 1200 / 2400 = 0.5 days.
    summary = build_summary(results, total_candidates=1202, elapsed_seconds=72.0, dry_run=True)
    assert summary["dry_run"] is True
    assert summary["sites_read"] == 1
    assert summary["sites_with_meeting_page"] == 1
    assert summary["pages_found_total"] == 2
    assert summary["counts_by_kind"] == {"ical": 1, "platform": 1}
    assert summary["counts_by_platform"] == {"legistar": 1}
    assert summary["hosts_skipped"]["by_reason"] == {"http_403": 1}
    assert summary["sites_per_hour"] == 100.0
    assert summary["remaining_sites"] == 1200
    assert summary["projected_days_left"] == 0.5

    # Zero elapsed / zero remaining edge cases
    zero_summary = build_summary([], total_candidates=10, elapsed_seconds=0.0)
    assert zero_summary["sites_per_hour"] == 0.0
    assert zero_summary["projected_days_left"] is None

    done_summary = build_summary(results, total_candidates=2, elapsed_seconds=10.0)
    assert done_summary["remaining_sites"] == 0
    assert done_summary["projected_days_left"] == 0.0


def test_candidate_sql_and_load_candidates():
    assert _parse_states(["al,tn", "GA"]) == ["AL", "TN", "GA"]
    sql, params = _candidate_sql(["AL", "TN"], 100)
    assert "public.jurisdictions" in sql
    assert "public.jurisdiction_meeting_source" in sql
    assert "ORDER BY j.population DESC NULLS LAST" in sql
    assert "upper(j.state_code) = ANY(%s)" in sql
    assert params == [["AL", "TN"], 100]

    cur = MockCursor(
        fetchone_val=(19000,),
        fetchall_val=[("birmingham_0107000", "Birmingham", "AL", "https://birminghamal.gov", 197357)],
    )
    conn = MockConn(cur)
    sites, total = load_candidates(conn, states=["AL"], limit=1)
    assert total == 19000
    assert sites == [
        CandidateSite("birmingham_0107000", "https://birminghamal.gov", "Birmingham", "AL", 197357)
    ]


def test_dry_run_vs_apply_db_upsert(monkeypatch: pytest.MonkeyPatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            text="<html><body><a href='https://sample.legistar.com/Calendar.aspx'>Meetings</a></body></html>",
        )

    clock = FakeClock()
    candidates = [CandidateSite("sample_01", "https://sample.gov/", population=50000)]

    # Dry run must not write anything.
    dry_cur = MockCursor()
    dry_conn = MockConn(dry_cur)

    async def go_dry() -> dict[str, Any]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            _, summary = await run_find(
                candidates, apply=False, conn=dry_conn, client=client, clock=clock, sleep=clock.sleep, now_fn=lambda: FIXED_NOW
            )
            return summary

    dry_summary = asyncio.run(go_dry())
    assert dry_summary["dry_run"] is True
    assert dry_summary["rows_written"] == 0
    assert dry_cur.executed == []
    assert dry_conn.commits == 0

    # Apply run creates table if missing and upserts deduped rows.
    apply_cur = MockCursor()
    apply_conn = MockConn(apply_cur)
    try:
        import psycopg2.extras

        monkeypatch.setattr(
            psycopg2.extras,
            "execute_values",
            lambda cur, sql, argslist, **kwargs: cur.executemany(sql, list(argslist)),
        )
    except ImportError:
        pass
    captured_values: list[Any] = []

    def fake_upsert(conn: Any, findings: list[FoundMeetingPage]) -> int:
        captured_values.extend(findings)
        return upsert_findings(conn, findings)

    monkeypatch.setattr("scrapers.meeting_pages.find.upsert_findings", fake_upsert)

    async def go_apply() -> dict[str, Any]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            _, summary = await run_find(
                candidates, apply=True, conn=apply_conn, client=client, clock=clock, sleep=clock.sleep, now_fn=lambda: FIXED_NOW
            )
            return summary

    apply_summary = asyncio.run(go_apply())
    assert apply_summary["dry_run"] is False
    assert apply_summary["rows_written"] == 1
    assert apply_conn.commits == 1
    assert any(f"CREATE TABLE IF NOT EXISTS {TABLE}" in sql for sql, _ in apply_cur.executed)
    assert len(captured_values) == 1
    assert captured_values[0].url == "https://sample.legistar.com/"
    assert captured_values[0].kind == "platform"
    assert captured_values[0].platform == "legistar"
    assert captured_values[0].found_on == "https://sample.gov/"


def test_upsert_dedupes_by_pk_with_priority(monkeypatch: pytest.MonkeyPatch):
    cur = MockCursor()
    conn = MockConn(cur)
    try:
        import psycopg2.extras

        monkeypatch.setattr(
            psycopg2.extras,
            "execute_values",
            lambda c, sql, argslist, **kwargs: c.executemany(sql, list(argslist)),
        )
    except ImportError:
        pass
    rows = [
        FoundMeetingPage("j1", "https://city.gov/meetings", "calendar", None, "https://city.gov/", FIXED_NOW),
        FoundMeetingPage("j1", "https://city.gov/meetings", "agenda_list", None, "https://city.gov/", FIXED_NOW),
    ]
    written = upsert_findings(conn, rows)
    assert written == 1
    assert conn.commits == 1
    assert cur.executemany_calls
    _sql, vals = cur.executemany_calls[0]
    assert len(vals) == 1
    assert vals[0][2] == "agenda_list"


def test_cli_parser_defaults():
    args = build_parser().parse_args([])
    assert args.limit is None
    assert args.states is None
    assert args.hosts_at_once == 8
    assert args.max_pages == 25
    assert args.min_interval == 2.0
    assert args.apply is False
