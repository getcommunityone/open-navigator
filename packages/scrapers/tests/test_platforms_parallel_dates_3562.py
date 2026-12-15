"""#3562: the portal reader reads many hosts at once (one request at a time per host) and dates the meetings
it used to save with none. No network: httpx.MockTransport and the hand-built fixtures in
``fixtures/platforms/dates_3562`` (vendor page structures; Granicus admits only named search engines, so no page
was recorded from a live portal).
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import httpx
import pytest

from scrapers.platforms import granicus, public_portals
from scrapers.platforms.dates import all_dates, find_date, url_date
from scrapers.platforms.discover import PortalTarget
from scrapers.platforms.http import Blocked, PoliteClient, pace_key
from scrapers.platforms.run import group_by_host, read_targets, target_host

FIX = Path(__file__).parent / "fixtures" / "platforms" / "dates_3562"


def fx(name: str) -> str:
    return (FIX / name).read_text()


# ----------------------------------------------------------------------- dates


@pytest.mark.parametrize(
    "text, expected",
    [
        ("12/02/2025 - 06:00 PM", date(2025, 12, 2)),
        ("Council 12-02-2025", date(2025, 12, 2)),
        ("2025-12-02T18:00:00", date(2025, 12, 2)),
        ("Sept. 9, 2025", date(2025, 9, 9)),
        ("Tuesday, October 7th, 2025", date(2025, 10, 7)),
        ("Regular Council - 02 Dec 2025", date(2025, 12, 2)),
        ("02-Dec-2025", date(2025, 12, 2)),
        ("posted 12/2/25", date(2025, 12, 2)),
        ("Meeting 12/02/2025 (posted 2025-11-20)", date(2025, 12, 2)),
    ],
)
def test_find_date_reads_the_forms_portals_write(text: str, expected: date) -> None:
    assert find_date(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Special Session",
        "01h 12m",
        "Item 13/45/2025",
        "Phone 205-555-1234",
        "Mayor 3, 2025",
        "Ordinance 1885-01-01",
        "clip 5101",
        "",
        None,
    ],
)
def test_find_date_refuses_non_dates(text) -> None:
    assert find_date(text) is None


def test_all_dates_counts_each_meeting_once() -> None:
    assert all_dates("Agenda Dec 2, 2025 Minutes 12/02/2025") == {date(2025, 12, 2)}
    assert all_dates("Dec 2, 2025 and Dec 9, 2025") == {date(2025, 12, 2), date(2025, 12, 9)}


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://x.s3.amazonaws.com/cityx/Minutes_07152025.pdf", date(2025, 7, 15)),
        ("https://x.example/files/Agenda_20251202.pdf", date(2025, 12, 2)),
        ("/bc-planning/page/planning-board-agenda-2025-11-03", date(2025, 11, 3)),
        ("https://x.example/meeting?date=12%2F02%2F2025", date(2025, 12, 2)),
        (
            "https://cityx.granicus.com/MediaPlayer.php?view_id=2&clip_id=20251202",
            None,
        ),  # an id in a query never counts
        ("https://x.iqm2.com/Citizens/Detail_Meeting.aspx?ID=2301", None),
        (None, None),
    ],
)
def test_url_date(url, expected) -> None:
    assert url_date(url) == expected


def test_granicus_parse_date_keeps_whole_cell_forms() -> None:
    assert granicus.parse_date("Dec 02, 2025") == date(2025, 12, 2)
    assert granicus.parse_date("12/02/25") == date(2025, 12, 2)
    assert granicus.parse_date("Tue, 02 Dec 2025") == date(2025, 12, 2)
    assert granicus.parse_date("6:00 PM Dec 2, 2025") == date(2025, 12, 2)  # the time no longer swallows the date


# ----------------------------------------------------------------------- Granicus


def test_granicus_view_publisher_dates_rows_it_used_to_leave_blank() -> None:
    rows = granicus.parse_view_publisher(fx("granicus_view_publisher_undated.html"), "cityx.granicus.com", 2)
    by_id = {r["clip_id"] or f"e{r['event_id']}": r["meeting_date"] for r in rows}
    assert by_id == {
        "e901": date(2025, 12, 2),  # "12/02/2025 - 06:00 PM"
        "5101": date(2025, 11, 18),  # only in the name cell, numeric
        "5102": date(2025, 9, 9),  # "Sept. 9, 2025"
        "5103": date(2025, 10, 7),  # "Tuesday, October 7th, 2025"
        "5104": date(2025, 8, 5),  # in a <th>, not a <td>
        "5105": date(2025, 7, 15),  # only in the minutes PDF's file name
        "5106": date(2025, 6, 2),  # day first
        "5107": None,  # no date anywhere: stays empty, never guessed
    }


def test_granicus_rss_iso_pubdate_and_title_fallback() -> None:
    items = granicus.parse_rss(fx("granicus_rss_undated.xml"))
    assert [i["meeting_date"] for i in items] == [date(2025, 12, 2), date(2025, 11, 20), None]


# ----------------------------------------------------------------------- the listing vendors


def _dates(meetings) -> dict[str, date | None]:
    return {m.detail_url.rsplit("/", 1)[-1]: m.meeting_date for m in meetings}


def test_civicweb_day_first_titles() -> None:
    ms = public_portals.meetings_from_listing(
        fx("civicweb_meeting_schedule.html"),
        "https://cityx.civicweb.net/Portal/MeetingSchedule.aspx",
        platform="civicweb",
    )
    assert sorted(m.meeting_date for m in ms) == [date(2025, 11, 18), date(2025, 12, 2)]


def test_municode_meetings_date_from_row_and_url_not_from_nav() -> None:
    ms = public_portals.meetings_from_listing(
        fx("municode_meetings_listing.html"), "https://cityx-fl.municodemeetings.com/", platform="municode_meetings"
    )
    got = _dates(ms)
    assert got["city-commission-regular-meeting-1209"] == date(2025, 12, 9)
    assert got["city-commission-regular-meeting-1209#video"] == date(2025, 12, 9)
    assert got["city-commission-regular-meeting-1125"] == date(2025, 11, 25)
    assert got["planning-board-agenda-2025-11-03"] == date(2025, 11, 3)
    assert got["calendar"] is None  # a nav link inside a list gets no date


def test_municode_since_filter_now_drops_old_rows() -> None:
    ms = public_portals.meetings_from_listing(
        fx("municode_meetings_listing.html"),
        "https://cityx-fl.municodemeetings.com/",
        platform="municode_meetings",
        since=date(2025, 12, 1),
    )
    assert {m.meeting_date for m in ms} == {date(2025, 12, 9), None}


def test_iqm2_date_from_sibling_row_div() -> None:
    ms = public_portals.meetings_from_listing(
        fx("iqm2_calendar.html"), "https://cityx.iqm2.com/Citizens/Calendar.aspx", platform="iqm2"
    )
    assert {m.title: m.meeting_date for m in ms} == {
        "City Council - Regular Meeting": date(2025, 12, 2),
        "Planning Commission": date(2025, 11, 20),
    }


def test_escribe_date_from_meeting_row() -> None:
    ms = public_portals.meetings_from_escribe(fx("escribe_listing.html"), "https://pub-cityx.escribemeetings.com/")
    assert {m.title: m.meeting_date for m in ms} == {
        "Regular Council": date(2025, 12, 2),
        "Finance Committee": date(2025, 11, 17),
    }
    assert next(m for m in ms if m.title == "Regular Council").has_video


def test_one_blocks_dates_never_bleed_onto_another_meeting() -> None:
    ms = public_portals.meetings_from_listing(
        fx("listing_two_dates_one_block.html"), "https://cityx.novusagenda.com/", platform="novusagenda"
    )
    assert len(ms) == 2 and all(m.meeting_date is None for m in ms)


# ----------------------------------------------------------------------- hosts


def test_pace_key_and_target_host_treat_shared_vendor_hosts_as_one() -> None:
    assert pace_key("https://player.vimeo.com/video/1") == "vimeo.com"
    assert pace_key("vimeo.com") == "vimeo.com"
    assert pace_key("https://webapi.legistar.com/v1/x/events") == "webapi.legistar.com"
    assert pace_key("Loudoun.Granicus.com") == "loudoun.granicus.com"
    assert target_host(PortalTarget("legistar", "dakota", None, None)) == "webapi.legistar.com"
    assert target_host(PortalTarget("legistar", "seattle", None, None)) == "webapi.legistar.com"
    assert (
        target_host(PortalTarget("vimeo", "vimeo.com/cityx", None, None, url="https://vimeo.com/cityx")) == "vimeo.com"
    )
    assert target_host(PortalTarget("granicus", "loudoun.granicus.com", None, None)) == "loudoun.granicus.com"
    assert (
        target_host(
            PortalTarget(
                "civicclerk",
                "tuscaloosaal.portal.civicclerk.com",
                None,
                None,
                url="https://tuscaloosaal.portal.civicclerk.com/",
            )
        )
        == "tuscaloosaal.api.civicclerk.com"
    )
    assert (
        target_host(
            PortalTarget("iqm2", "cityx.iqm2.com", None, None, url="https://cityx.iqm2.com/Citizens/Default.aspx")
        )
        == "cityx.iqm2.com"
    )


def test_group_by_host_keeps_first_seen_order() -> None:
    ts = [
        PortalTarget("legistar", "a", None, None),
        PortalTarget("iqm2", "x.iqm2.com", None, None, url="https://x.iqm2.com/"),
        PortalTarget("legistar", "b", None, None),
    ]
    groups = group_by_host(ts)
    assert [[t.portal for t in g] for g in groups] == [["a", "b"], ["x.iqm2.com"]]


# ----------------------------------------------------------------------- parallel reads


def _args() -> argparse.Namespace:
    return argparse.Namespace(since=date(2025, 1, 1), granicus_view_id=None, full=True, max_events=10, apply=False)


class Recorder:
    """An async mock transport that records overlapping requests, overall and per host."""

    def __init__(self, status_for=None) -> None:
        self.in_flight: Counter[str] = Counter()
        self.max_per_host: Counter[str] = Counter()
        self.total = 0
        self.max_total = 0
        self.urls: list[str] = []
        self.status_for = status_for or (lambda url: None)

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        host = pace_key(request.url.host)
        self.urls.append(str(request.url))
        self.in_flight[host] += 1
        self.total += 1
        self.max_per_host[host] = max(self.max_per_host[host], self.in_flight[host])
        self.max_total = max(self.max_total, self.total)
        try:
            await asyncio.sleep(0.005)
            path = request.url.path
            forced = self.status_for(str(request.url))
            if forced:
                return httpx.Response(forced, text="")
            if path == "/robots.txt":
                return httpx.Response(404, text="")
            if "legistar" in request.url.host:
                return httpx.Response(200, json=[])
            return httpx.Response(
                200,
                text='<html><body><div><a href="/Detail_Meeting.aspx?ID=1">Council</a> Dec 2, 2025</div></body></html>',
                headers={"content-type": "text/html"},
            )
        finally:
            self.in_flight[host] -= 1
            self.total -= 1


def _targets(n_hosts: int, n_legistar: int) -> list[PortalTarget]:
    ts = [
        PortalTarget("iqm2", f"city{i}.iqm2.com", f"j{i}", "AL", url=f"https://city{i}.iqm2.com/Citizens/Default.aspx")
        for i in range(n_hosts)
    ]
    for k in range(n_legistar):
        ts.insert(k * 3, PortalTarget("legistar", f"client{k}", f"l{k}", "AL"))
    return ts


def _read(recorder: Recorder, targets, concurrency: int):
    async def go():
        http = PoliteClient(
            httpx.AsyncClient(transport=httpx.MockTransport(recorder)), min_interval_s=0, use_vpn_bypass=False
        )
        async with http:
            return await read_targets(http, targets, _args(), None, concurrency=concurrency), http

    return asyncio.run(go())


def test_reads_many_hosts_at_once_but_one_request_per_host() -> None:
    rec = Recorder()
    targets = _targets(20, 4)
    results, _ = _read(rec, targets, concurrency=16)
    assert [(r.platform, r.portal) for r in results] == [(t.platform, t.portal) for t in targets]  # target order
    assert all(r.status in ("ok", "empty") for r in results)
    assert max(rec.max_per_host.values()) == 1  # never two requests to one host side by side
    assert rec.max_per_host["webapi.legistar.com"] == 1  # every Legistar client shares that host
    assert 1 < rec.max_total <= 16


def test_concurrency_caps_hosts_at_once() -> None:
    rec = Recorder()
    _read(rec, _targets(20, 0), concurrency=4)
    assert 1 < rec.max_total <= 4


def test_concurrency_one_reads_one_portal_at_a_time_in_order() -> None:
    rec = Recorder()
    targets = _targets(5, 0)
    results, _ = _read(rec, targets, concurrency=1)
    assert rec.max_total == 1
    assert [r.portal for r in results] == [t.portal for t in targets]
    first_hits = [u.split("/")[2] for u in rec.urls]
    assert list(dict.fromkeys(first_hits)) == [t.portal for t in targets]


def test_a_429_stops_the_shared_host_for_the_rest_of_the_run() -> None:
    rec = Recorder(status_for=lambda url: 429 if "/v1/client0/" in url else None)
    targets = [PortalTarget("legistar", f"client{k}", None, None) for k in range(3)] + _targets(2, 0)
    results, http = _read(rec, targets, concurrency=16)
    by_portal = {r.portal: r for r in results}
    assert by_portal["client0"].status == "blocked"
    assert by_portal["client1"].status == "blocked" and "not sent" in by_portal["client1"].detail
    assert by_portal["client2"].status == "blocked"
    assert not [u for u in rec.urls if "/v1/client1/" in u or "/v1/client2/" in u]  # nothing sent after the 429
    assert http.stopped_hosts == {"webapi.legistar.com": "http_429"}
    assert by_portal["city0.iqm2.com"].status == "ok"  # other hosts carry on


def test_a_403_page_stops_that_host_only() -> None:
    rec = Recorder(status_for=lambda url: 403 if "city1.iqm2.com/Citizens" in url else None)

    async def go():
        http = PoliteClient(
            httpx.AsyncClient(transport=httpx.MockTransport(rec)), min_interval_s=0, use_vpn_bypass=False
        )
        async with http:
            with pytest.raises(Blocked):
                await http.get("https://city1.iqm2.com/Citizens/Default.aspx")
            sent = len(rec.urls)
            with pytest.raises(Blocked, match="not sent"):
                await http.get("https://city1.iqm2.com/Citizens/Calendar.aspx")
            assert len(rec.urls) == sent
            ok = await http.get("https://city2.iqm2.com/Citizens/Default.aspx")
            assert ok.status_code == 200

    asyncio.run(go())


def test_vimeo_subdomains_share_one_lock() -> None:
    rec = Recorder()
    per_host: defaultdict[str, int] = defaultdict(int)

    async def go():
        http = PoliteClient(
            httpx.AsyncClient(transport=httpx.MockTransport(rec)), min_interval_s=0, use_vpn_bypass=False
        )
        async with http:
            await asyncio.gather(
                *(
                    http.get(u)
                    for u in (
                        "https://vimeo.com/api/v2/cityx/videos.json",
                        "https://player.vimeo.com/video/1",
                        "https://api.vimeo.com/videos/2",
                        "https://vimeo.com/api/v2/cityy/videos.json",
                    )
                )
            )
        per_host["vimeo.com"] = rec.max_per_host["vimeo.com"]

    asyncio.run(go())
    assert per_host["vimeo.com"] == 1


def test_the_same_target_twice_gets_a_result_each_time() -> None:
    rec = Recorder()
    t = PortalTarget("iqm2", "city0.iqm2.com", "j0", "AL", url="https://city0.iqm2.com/Citizens/Default.aspx")
    results, _ = _read(rec, [t, t], concurrency=16)
    assert [r.portal for r in results] == ["city0.iqm2.com", "city0.iqm2.com"]


def test_a_long_block_is_not_a_row() -> None:
    filler = "Public notice text. " * 100
    html = f'<html><body><div><a href="/meeting/agenda-9">Agenda</a> {filler} Dec 2, 2025</div></body></html>'
    ms = public_portals.meetings_from_listing(html, "https://cityx.primegov.com/", platform="primegov")
    assert [m.meeting_date for m in ms] == [None]
