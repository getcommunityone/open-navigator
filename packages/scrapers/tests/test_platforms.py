"""Granicus / Legistar meeting readers (#536). No network: httpx.MockTransport + fixtures.

Fixtures in ``fixtures/platforms``: ``legistar_*.json`` were recorded from the public
Legistar Web API on 2026-11-17 and trimmed. ``granicus_*`` are hand-built in the
Granicus page structure: Granicus portals disallow all crawlers in robots.txt, so no
page was recorded from one.
"""

from __future__ import annotations

import asyncio
import json
from datetime import date
from pathlib import Path
from typing import Callable

import httpx
import pytest

from scrapers.platforms import granicus, legistar
from scrapers.platforms.discover import Candidate, candidate_slugs, legistar_client_from_url, probe_legistar, survey_targets
from scrapers.platforms.http import Blocked, PlatformFetchError, PoliteClient, RobotsDisallowed
from scrapers.platforms.model import CaptionCue, MeetingCaption, PlatformMeeting, PortalResult
from scrapers.platforms.store import _upsert_sql, caption_row, meeting_row, portal_row
from scrapers.discovery.survey_meeting_sources import Government

FIX = Path(__file__).parent / "fixtures" / "platforms"


def fx(name: str) -> str:
    return (FIX / name).read_text()


def polite(handler: Callable[[httpx.Request], httpx.Response]) -> PoliteClient:
    return PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), min_interval_s=0, use_vpn_bypass=False)


def run(coro):
    return asyncio.run(coro)


# ----------------------------------------------------------------------- http


def test_granicus_search_engine_only_robots_still_reads_the_archive():
    """Granicus lets in Googlebot and disallows every other crawler. The public archive is still read."""
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: Googlebot\nDisallow: /JSON.php\n\nUser-agent: *\nDisallow: /\n")
        return httpx.Response(200, text="<html>archive</html>")

    async def go():
        async with polite(handler) as http:
            page = await http.get("https://x.granicus.com/ViewPublisher.php?view_id=1")
            with pytest.raises(RobotsDisallowed):
                await http.get("https://x.granicus.com/JSON.php")
            with pytest.raises(RobotsDisallowed):
                await http.get("https://x.example/ViewPublisher.php?view_id=1")
            return page

    page = run(go())
    assert page.status_code == 200
    assert seen == ["/robots.txt", "/ViewPublisher.php", "/robots.txt"]


def test_robots_404_allows_and_user_agent_is_descriptive():
    agents: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        agents.append(req.headers["user-agent"])
        if req.url.path == "/robots.txt":
            return httpx.Response(404, text="nope")
        return httpx.Response(200, json=[])

    async def go():
        async with polite(handler) as http:
            return await http.get("https://webapi.legistar.com/v1/x/events")

    assert run(go()).status_code == 200
    assert all(a.startswith("OpenNavigatorMeetingReader/") and "@" not in a for a in agents)


def test_robots_5xx_means_disallow():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(503) if req.url.path == "/robots.txt" else httpx.Response(200)

    async def go():
        async with polite(handler) as http:
            return await http.allowed("https://x.example/page")

    assert run(go()) is False


def test_robots_timeout_is_an_error_not_robots_disallowed():
    """#1503: a robots.txt that times out says nothing about what the host allows."""
    paths = []

    def handler(req: httpx.Request) -> httpx.Response:
        paths.append(req.url.path)
        if req.url.path == "/robots.txt":
            raise httpx.ReadTimeout("timed out", request=req)
        return httpx.Response(200, text="<html></html>")

    async def go():
        async with polite(handler) as http:
            from scrapers.platforms.public_portals import read_portal

            return await read_portal(
                http, platform="iqm2", url="https://x.iqm2.com/Citizens/Calendar.aspx"
            )

    res = run(go())
    assert res.status == "error" and not res.meetings
    assert "robots.txt" in res.detail
    assert paths == ["/robots.txt"]


def test_robots_timeout_raises_a_fetch_error_that_is_not_robots_disallowed():
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=req)

    async def go():
        async with polite(handler) as http:
            await http.get("https://x.example/page")

    with pytest.raises(PlatformFetchError) as info:
        run(go())
    assert not isinstance(info.value, RobotsDisallowed)
    assert info.value.status == "error"


def test_403_is_reported_as_blocked_not_retried_around():
    calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403, text="Access denied", headers={"content-type": "text/html"})

    async def go():
        async with polite(handler) as http:
            with pytest.raises(Blocked):
                await http.get("https://x.example/page")

    run(go())
    assert calls.count("/page") == 1


# ----------------------------------------------------------------------- legistar


def test_rtf_to_text():
    rtf = r"{\rtf1\ansi{\fonttbl{\f0\fnil Arial;}}{\colortbl ;\red0\green0\blue0;}\pard\fs24 Called to order at 9:00 a.m.\par Motion \'93carried\'94 " + "\\" + r"u8212? 7-0.\par}"
    assert legistar.rtf_to_text(rtf) == "Called to order at 9:00 a.m.\nMotion “carried” — 7-0."
    assert legistar.rtf_to_text("  plain text ") == "plain text"
    assert legistar.rtf_to_text(None) is None


def test_classify_error():
    payload = json.loads(fx("legistar_not_configured.json"))
    assert legistar.classify_error(payload)[0] == "not_configured"
    assert legistar.classify_error([]) is None


def test_meeting_from_recorded_event_and_items():
    events = {e["EventId"]: e for e in json.loads(fx("legistar_dakota_events.json"))}
    items = json.loads(fx("legistar_dakota_1505_eventitems.json"))
    m = legistar.meeting_from_event(
        "dakota", events[1505], items, jurisdiction_id="dakota_27037", state_code="MN", granicus_host="dakota.granicus.com"
    )
    assert m.meeting_uid == "dakota:1505"
    assert m.meeting_date == date(2026, 10, 27)
    assert m.body_name == "Board of Commissioners"
    assert m.agenda_url.endswith("_Agenda.pdf") and m.minutes_url.endswith("_Minutes.pdf")
    assert m.video_clip_id == "1357"
    assert m.video_url == "https://dakota.granicus.com/MediaPlayer.php?clip_id=1357"
    assert m.video_url_source == "granicus_clip"
    assert m.transcription_status == "queued_whisper"
    assert m.minutes_text and "{\\rtf" not in m.minutes_text and "called to order" in m.minutes_text.lower()
    assert m.agenda_text and "Call to Order" in m.agenda_text
    assert m.source_modified_at is not None and m.source_modified_at.tzinfo is not None


def test_clip_without_known_host_is_not_queued():
    event = json.loads(fx("legistar_dakota_events.json"))[0]
    m = legistar.meeting_from_event("dakota", event, None)
    assert m.video_url is None
    assert m.transcription_status == "video_url_unknown"
    assert m.agenda_text is None and m.minutes_text is None


def test_minutes_text_needs_a_note_or_action_text():
    assert legistar.minutes_text([{"EventItemTitle": "Item", "EventItemPassedFlagName": "Pass"}]) is None


def test_minutes_text_includes_roll_call_votes():
    items = [
        {
            "EventItemId": 1,
            "EventItemTitle": "Approve agenda",
            "EventItemMinutesSequence": 1,
            "EventItemActionName": "Approved",
            "EventItemActionText": "Motion carried.",
            "EventItemPassedFlagName": "Pass",
        }
    ]
    votes = {
        1: [
            {"VoteId": 10, "VotePersonName": "Ada", "VoteValueName": "Ayes", "VoteSort": 1},
            {"VoteId": 11, "VotePersonName": "Bea", "VoteValueName": "Nays", "VoteSort": 2},
        ]
    }
    text = legistar.minutes_text(items, votes)
    assert text is not None
    assert "Action: Approved - Pass" in text
    assert "Roll call: Ada: Ayes; Bea: Nays" in text
    payload = legistar.votes_json_payload(items, votes)
    assert payload[0]["event_item_id"] == 1
    assert payload[0]["votes"][0]["person_name"] == "Ada"


def test_events_url_filters_dates():
    url = legistar.events_url("dakota", date(2025, 1, 1), until=date(2026, 1, 1))
    assert "datetime%272025-01-01%27" in url and "datetime%272026-01-01%27" in url and "%24top" not in url


def test_read_client_skips_unchanged_and_reports_not_configured():
    events = json.loads(fx("legistar_dakota_events.json"))
    items = fx("legistar_dakota_1505_eventitems.json")
    item_calls = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path.startswith("/v1/loudoun/"):
            return httpx.Response(500, text=fx("legistar_not_configured.json"))
        if req.url.path.endswith("/votes"):
            return httpx.Response(200, json=[])
        if req.url.path.endswith("/eventitems"):
            item_calls.append(req.url.path)
            return httpx.Response(200, text=items)
        return httpx.Response(200, json=events)

    known = {"dakota:1500": legistar._parse_utc(events[0]["EventLastModifiedUtc"])}

    async def go():
        async with polite(handler) as http:
            ok = await legistar.read_client(http, "dakota", since=date(2026, 1, 1), known_modified=known,
                                            today=date(2026, 11, 17))
            bad = await legistar.read_client(http, "loudoun", since=date(2026, 1, 1))
            return ok, bad

    ok, bad = run(go())
    assert ok.status == "ok"
    assert [m.meeting_uid for m in ok.meetings] == ["dakota:1505"]
    assert item_calls == ["/v1/dakota/events/1505/eventitems"]
    assert bad.status == "not_configured" and not bad.meetings


# ----------------------------------------------------------------------- granicus


def test_parse_view_publisher_rows():
    rows = granicus.parse_view_publisher(fx("granicus_view_publisher.html"), "example.granicus.com", 1)
    by = {(r["clip_id"], r["event_id"]): r for r in rows}
    council = by[("5501", None)]
    assert council["name"] == "City Council Regular Meeting"
    assert council["meeting_date"] == date(2026, 11, 4)
    assert council["minutes_url"] == "https://example.granicus.com/MinutesViewer.php?view_id=1&clip_id=5501"
    assert council["video_url"] == "https://example.granicus.com/MediaPlayer.php?view_id=1&clip_id=5501"
    assert by[("5490", None)]["agenda_url"] is None
    upcoming = by[(None, "901")]
    assert upcoming["meeting_date"] == date(2026, 12, 2) and upcoming["video_url"] is None
    m = granicus.meeting_from_row("example.granicus.com", upcoming)
    assert m.meeting_uid == "example.granicus.com:event901" and m.transcription_status == "no_video"


def test_parse_rss():
    (item,) = granicus.parse_rss(fx("granicus_rss.xml"))
    assert item["clip_id"] == "5501" and item["meeting_date"] == date(2026, 11, 4)


def test_captions_from_player_track():
    url = granicus.caption_track_url(fx("granicus_player.html"), "https://example.granicus.com/MediaPlayer.php?clip_id=5501")
    assert url == "https://example.granicus.com/videos/5501/captions.vtt"
    cues = granicus.parse_captions(fx("granicus_captions.vtt"))
    assert [c.start for c in cues] == [1.0, 4.5]
    assert cues[0].text == "Good evening, I call this meeting to order."
    assert cues[1].duration == 4.75


def test_read_portal_robots_disallowed_makes_no_page_request():
    paths = []

    def handler(req: httpx.Request) -> httpx.Response:
        paths.append(req.url.path)
        return httpx.Response(200, text="User-agent: *\nDisallow: /\n")

    async def go():
        async with polite(handler) as http:
            return await granicus.read_portal(http, "https://loudoun.granicus.com/")

    res = run(go())
    assert res.status == "robots_disallowed" and not res.meetings
    assert paths == ["/robots.txt"]


def test_read_portal_allowed_reads_rows_and_captions():
    pages = {
        "/robots.txt": (404, ""),
        "/ViewPublisher.php": (200, fx("granicus_view_publisher.html")),
        "/MediaPlayer.php": (200, fx("granicus_player.html")),
        "/videos/5501/captions.vtt": (200, fx("granicus_captions.vtt")),
    }

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/MediaPlayer.php" and req.url.params.get("clip_id") != "5501":
            return httpx.Response(200, text="<html>no captions</html>")
        status, body = pages.get(req.url.path, (404, ""))
        return httpx.Response(status, text=body)

    async def go():
        async with polite(handler) as http:
            return await granicus.read_portal(http, "example.granicus.com", jurisdiction_id="example_0100000")

    res = run(go())
    assert res.status == "ok"
    status = {m.meeting_uid: m.transcription_status for m in res.meetings}
    assert status == {
        "example.granicus.com:event901": "no_video",
        "example.granicus.com:clip5501": "captions",
        "example.granicus.com:clip5490": "queued_whisper",
    }
    cap = next(m.caption for m in res.meetings if m.caption)
    assert cap.caption_source == "granicus_vtt" and "data center rezoning" in cap.raw_text


# ----------------------------------------------------------------------- discover / store


def test_public_portals_read_the_vendor_list():
    from scrapers.platforms.public_portals import (
        meetings_from_agenda_center,
        meetings_from_civicclerk,
        meetings_from_escribe,
        meetings_from_swagit,
    )

    (meeting,) = meetings_from_civicclerk(
        [{
            "id": 10, "eventName": "City Council", "startDateTime": "2026-03-02T18:00:00Z",
            "isDeleted": False, "hasMedia": True, "youtubeVideoId": "abc123",
            "eventCategoryName": "Council", "eventLocation": {"address1": "1 Main", "city": "Apopka", "state": "FL"},
        }],
        tenant="apopkafl", since=date(2026, 1, 1),
    )
    assert meeting.meeting_date == date(2026, 3, 2)
    assert meeting.video_url == "https://www.youtube.com/watch?v=abc123"
    assert meetings_from_civicclerk(
        [{"id": 1, "isDeleted": True, "startDateTime": "2026-03-02T18:00:00Z"}], tenant="apopkafl",
    ) == []

    html = '<a href="/AgendaCenter/ViewFile/Agenda/_03022026-9">Agenda</a><a href="/AgendaCenter/ViewFile/Minutes/_03022026-9">Minutes</a>'
    (agenda,) = meetings_from_agenda_center(html, "https://fortmyers.gov/AgendaCenter", since=date(2026, 1, 1))
    assert agenda.meeting_date == date(2026, 3, 2) and agenda.minutes_url and agenda.agenda_url

    html = '<a href="/Meeting.aspx?Id=abc&lang=English">Council</a><a href="/VideoStream.aspx?MeetingId=abc">Video</a>'
    (meeting,) = meetings_from_escribe(html, "https://pub-capecoral.escribemeetings.com/")
    assert meeting.video_url.endswith("MeetingId=abc") and meeting.meeting_uid.endswith(":abc")

    html = '<a href="/videos/405753">March 2, 2026 Regular Meeting</a><a href="/videos/405753/agenda">Agenda</a>'
    (meeting,) = meetings_from_swagit(html, "https://baycountyfl.new.swagit.com/views/240/regular-meeting")
    assert meeting.video_clip_id == "405753" and meeting.agenda_url.endswith("/agenda")
    assert meeting.meeting_date == date(2026, 3, 2)


def test_swagit_parses_dates_from_table_rows_and_cells():
    """#2013: classic Swagit puts dates in a sibling <td>; new.swagit.com puts them after <br>."""
    from scrapers.platforms.public_portals import meetings_from_swagit

    classic = """
    <table>
      <tr>
        <td><a href="/videos/410848">Commissioners Court</a></td>
        <td nowrap="">Nov 24, 2026</td>
        <td>01h 19m</td>
        <td><a href="/videos/410848">Video</a> <a href="/videos/410848/agenda">Agenda</a></td>
      </tr>
      <tr>
        <td><a href="/videos/408247">Special Commissioners Court</a></td>
        <td>11/10/2026</td>
        <td>31m 11s</td>
        <td><a href="/videos/408247/agenda">Agenda</a></td>
      </tr>
    </table>
    """
    rows = {m.video_clip_id: m for m in meetings_from_swagit(classic, "https://elliscountytx.swagit.com/")}
    assert rows["410848"].meeting_date == date(2026, 11, 24)
    assert rows["410848"].agenda_url == "https://elliscountytx.swagit.com/videos/410848/agenda"
    assert rows["408247"].meeting_date == date(2026, 11, 10)
    assert rows["408247"].agenda_url == "https://elliscountytx.swagit.com/videos/408247/agenda"

    new_swagit = """
    <table>
      <tr>
        <td><a href="/videos/96767">Commissioners Court</a><br/>Sep 22, 2014</td>
        <td>01h 48m<br/>33 items</td>
      </tr>
    </table>
    """
    (m_new,) = meetings_from_swagit(new_swagit, "https://elliscountytx.new.swagit.com/")
    assert m_new.video_clip_id == "96767"
    assert m_new.meeting_date == date(2014, 9, 22)

    # Multi-meeting containers must never bleed one meeting's date onto another.
    mixed = """
    <li>
      <a href="/videos/1">Meeting A</a>
      <a href="/videos/2">Meeting B</a>
      <span>Dec 1, 2026</span>
    </li>
    """
    mixed_rows = {m.video_clip_id: m for m in meetings_from_swagit(mixed, "https://example.swagit.com/")}
    assert mixed_rows["1"].meeting_date is None and mixed_rows["2"].meeting_date is None

    # ISO-8601 <time datetime="...">, <li> numeric dates, and backfilling date on a second link.
    extra_html = """
    <article>
      <a href="/videos/501">Council</a>
      <time datetime="2026-11-24T18:00:00Z">Yesterday</time>
    </article>
    <li><a href="/videos/502">Workshop</a> <span>11/25/2026</span></li>
    <div><a href="/videos/503">Budget Hearing</a></div>
    <tr><td><a href="/videos/503/agenda">Agenda</a></td><td>Nov 26, 2026</td></tr>
    """
    extra_rows = {m.video_clip_id: m for m in meetings_from_swagit(extra_html, "https://example.swagit.com/")}
    assert extra_rows["501"].meeting_date == date(2026, 11, 24)
    assert extra_rows["502"].meeting_date == date(2026, 11, 25)
    assert extra_rows["503"].meeting_date == date(2026, 11, 26)
    assert extra_rows["503"].agenda_url == "https://example.swagit.com/videos/503/agenda"


def test_civicclerk_maps_published_files_to_agenda_and_minutes_urls():
    """#2011: Agenda / Agenda Packet -> agenda_url; Minutes / Synopsis -> minutes_url; Presentation ignored."""
    from scrapers.platforms.public_portals import meetings_from_civicclerk

    events = [
        {
            "id": 952,
            "eventName": "City Council",
            "startDateTime": "2026-11-24T17:00:00Z",
            "isDeleted": False,
            "publishedFiles": [
                {"type": "Agenda Packet", "name": "City Council", "fileId": 311, "url": "stream/TUSCALOOSAAL/a.pdf"},
                {"type": "Other", "name": "Synopsis ", "fileId": 314, "url": "stream/TUSCALOOSAAL/b.pdf"},
            ],
        },
        {
            "id": 2032,
            "eventName": "Board of Supervisors",
            "startDateTime": "2026-11-18T14:00:00Z",
            "isDeleted": False,
            "publishedFiles": [
                {"type": "Agenda Packet", "name": "Full Packet", "fileId": 5409, "url": "stream/X/p.pdf"},
                {"type": "Agenda", "name": "Agenda", "fileId": 5408, "url": "stream/X/a.pdf"},
                {"type": "Other", "name": "CPC Presentation", "fileId": 5416, "url": "stream/X/pres.pdf"},
                {"type": "Minutes", "name": "Approved Minutes", "fileId": 5420, "url": "stream/X/min.pdf"},
            ],
        },
        {
            "id": 2033,
            "eventName": "Fallback URL Event",
            "startDateTime": "2026-11-10T14:00:00Z",
            "isDeleted": False,
            "publishedFiles": [
                {"type": "Agenda", "name": "Agenda", "fileId": 0, "streamUrl": "https://files.example/agenda.pdf"},
                {"type": "Other", "name": "Draft Minutes", "fileId": None, "url": "https://files.example/min.pdf"},
            ],
        },
    ]
    by_id = {
        m.meeting_uid: m
        for m in meetings_from_civicclerk(events, tenant="tuscaloosaal", since=date(2025, 1, 1))
    }
    m1 = by_id["tuscaloosaal.portal.civicclerk.com:952"]
    assert m1.agenda_url == "https://tuscaloosaal.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=311,plainText=false)"
    assert m1.minutes_url == "https://tuscaloosaal.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=314,plainText=false)"

    # Standalone "Agenda" preferred over "Agenda Packet"; "Minutes" preferred; "Presentation" ignored.
    m2 = by_id["tuscaloosaal.portal.civicclerk.com:2032"]
    assert m2.agenda_url == "https://tuscaloosaal.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=5408,plainText=false)"
    assert m2.minutes_url == "https://tuscaloosaal.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=5420,plainText=false)"

    # When fileId is missing/zero, fall back to already-absolute streamUrl/url.
    m3 = by_id["tuscaloosaal.portal.civicclerk.com:2033"]
    assert m3.agenda_url == "https://files.example/agenda.pdf"
    assert m3.minutes_url == "https://files.example/min.pdf"


def test_civicclerk_follows_odata_nextlink_and_stops_at_since():
    """#2011: _read_civicclerk follows @odata.nextLink across pages until --since, upgrades http->https, and rejects off-host."""
    from scrapers.platforms.public_portals import _read_civicclerk

    page1_url = "https://tuscaloosaal.api.civicclerk.com/v1/Events?%24orderby=startDateTime+desc"
    # Proxy emits http:// nextLink -> reader upgrades to https:// before fetching.
    page2_raw = "http://tuscaloosaal.api.civicclerk.com/v1/Events?$orderby=startDateTime%20desc&$skiptoken=p2"
    page2_https = "https://tuscaloosaal.api.civicclerk.com/v1/Events?$orderby=startDateTime%20desc&$skiptoken=p2"
    page3_url = "https://tuscaloosaal.api.civicclerk.com/v1/Events?$orderby=startDateTime%20desc&$skiptoken=p3"

    pages = {
        page1_url: json.dumps({
            "value": [
                {"id": 101, "eventName": "Council Nov", "startDateTime": "2026-11-24T17:00:00Z", "publishedFiles": [{"type": "Agenda Packet", "fileId": "1"}]},
            ],
            "@odata.nextLink": page2_raw,
        }),
        page2_https: json.dumps({
            "value": [
                {"id": 100, "eventName": "Council Jan", "startDateTime": "2025-02-01T17:00:00Z", "publishedFiles": [{"type": "Synopsis", "fileId": 2}]},
                {"id": 99, "eventName": "Council Old", "startDateTime": "2024-12-15T17:00:00Z", "publishedFiles": [{"type": "Agenda Packet", "fileId": 3}]},
            ],
            "@odata.nextLink": page3_url,
        }),
        page3_url: json.dumps({
            "value": [{"id": 98, "eventName": "Too Old", "startDateTime": "2024-11-01T17:00:00Z"}],
            "@odata.nextLink": "https://evil.example/v1/Events",
        }),
    }

    class _FakePage:
        def __init__(self, text: str) -> None:
            self.text = text

    class _FakeHttp:
        def __init__(self) -> None:
            self.requested: list[str] = []

        async def get(self, url: str) -> _FakePage:
            self.requested.append(url)
            return _FakePage(pages[url])

    http = _FakeHttp()
    meetings = asyncio.run(
        _read_civicclerk(
            http,
            "https://tuscaloosaal.portal.civicclerk.com/",
            since=date(2025, 1, 1),
            jurisdiction_id="tuscaloosa_0177256",
            state_code="AL",
        )
    )
    assert [m.meeting_uid for m in meetings] == [
        "tuscaloosaal.portal.civicclerk.com:101",
        "tuscaloosaal.portal.civicclerk.com:100",
    ]
    assert meetings[0].agenda_url.endswith("fileId=1,plainText=false)")
    assert meetings[1].minutes_url.endswith("fileId=2,plainText=false)")
    # Page 2 had one in-range and one older event, so page 3 was checked and stopped when all dates < since.
    assert http.requested == [page1_url, page2_https, page3_url]

    # Off-host nextLink is ignored even without --since.
    http2 = _FakeHttp()
    pages_offhost = {
        page1_url: json.dumps({
            "value": [{"id": 101, "eventName": "Council", "startDateTime": "2026-11-24T17:00:00Z"}],
            "@odata.nextLink": "https://attacker.example/v1/Events",
        }),
    }

    async def _get_offhost(url: str) -> _FakePage:
        http2.requested.append(url)
        return _FakePage(pages_offhost[url])

    http2.get = _get_offhost  # type: ignore[method-assign]
    asyncio.run(_read_civicclerk(http2, "https://tuscaloosaal.portal.civicclerk.com/", since=None, jurisdiction_id=None, state_code=None))
    assert http2.requested == [page1_url]


def test_civicclerk_file_url_and_cli_tenant_validation():
    """#2011: fileId edge cases and --civicclerk-tenant validation."""
    from scrapers.platforms.public_portals import civicclerk_file_url
    from scrapers.platforms.run import resolve_civicclerk_tenant

    assert civicclerk_file_url({"fileId": True, "url": "stream/X/a.pdf"}, "tuscaloosaal") is None
    assert civicclerk_file_url({"fileId": -5, "url": "stream/X/a.pdf"}, "tuscaloosaal") is None
    assert civicclerk_file_url({"fileId": "42"}, "tuscaloosaal").endswith("fileId=42,plainText=false)")

    assert resolve_civicclerk_tenant("tuscaloosaal") == "tuscaloosaal"
    assert resolve_civicclerk_tenant("https://tuscaloosaal.portal.civicclerk.com/") == "tuscaloosaal"
    for bad in ("", "   ", "https://www.civicclerk.com/", "https://example.com/", "api"):
        with pytest.raises(SystemExit):
            resolve_civicclerk_tenant(bad)


def test_registered_portals_includes_tuscaloosa_civicclerk():
    """#2011: Tuscaloosa is registered as a CivicClerk portal."""
    from scrapers.platforms.discover import registered_targets

    al_cc = registered_targets(state_code="AL", platforms=["civicclerk"])
    assert any(
        t.portal == "tuscaloosaal.portal.civicclerk.com"
        and t.jurisdiction_id == "tuscaloosa_0177256"
        and t.state_code == "AL"
        for t in al_cc
    )
    assert registered_targets(state_code="TX", platforms=["civicclerk"]) == []


def test_vimeo_archive_keeps_dated_videos_and_skips_junk():
    from scrapers.platforms.public_video import meetings_from_vimeo, vimeo_key

    assert vimeo_key("https://vimeo.com/lakelandgov") == "lakelandgov"
    assert vimeo_key("https://vimeo.com/showcase/9027603") == "showcase/9027603"
    assert vimeo_key("https://vimeo.com/1004630399") == "1004630399"
    assert vimeo_key("https://player.vimeo.com/video/76979871") == "76979871"
    assert vimeo_key("https://vimeo.com/${") is None
    assert vimeo_key("https://vimeo.com/join") is None

    meetings = meetings_from_vimeo(
        [
            {"id": 1, "title": "City Commission", "url": "https://vimeo.com/1", "upload_date": "2026-03-02 18:00:00"},
            {"id": 2, "title": "Older", "url": "https://vimeo.com/2", "upload_date": "2024-12-01 12:00:00"},
            {"id": 1, "title": "dup", "url": "https://vimeo.com/1", "upload_date": "2026-03-02 18:00:00"},
        ],
        portal="lakelandgov",
        since=date(2025, 1, 1),
        jurisdiction_id="lakeland_1238250",
        state_code="FL",
    )
    assert len(meetings) == 1
    assert meetings[0].meeting_uid == "vimeo:1"
    assert meetings[0].meeting_date == date(2026, 3, 2)
    assert meetings[0].video_url == "https://vimeo.com/1"
    assert "description" not in meetings[0].raw

    rows = [
        {"jurisdiction_id": "lakeland_1238250", "state_code": "FL", "platform": "vimeo", "url": "https://vimeo.com/lakelandgov", "data_center_site_id": "s"},
        {"jurisdiction_id": "lakeland_1238250", "state_code": "FL", "platform": "vimeo", "url": "https://vimeo.com/showcase/9027603", "data_center_site_id": None},
        {"jurisdiction_id": "miami_beach_1245025", "state_code": "FL", "platform": "vimeo", "url": "https://vimeo.com/${", "data_center_site_id": None},
    ]
    targets = survey_targets(rows)
    assert [(t.platform, t.portal) for t in targets] == [
        ("vimeo", "lakelandgov"),
        ("vimeo", "showcase/9027603"),
    ]


@pytest.mark.parametrize(
    ("title", "uploaded", "expected"),
    [
        ("2026 Dec 2 - Special City Council Meeting", "2026-12-01 14:50:17", date(2026, 12, 2)),
        ("2026 - December 14 - Committee on Finance", "2026-12-18 12:47:45", date(2026, 12, 14)),
        ("(DPD) CPC Dec 17 2026", "2026-12-03 17:31:29", date(2026, 12, 17)),
        ("City of Chicago Livestream 1", "2026-12-22 12:11:15", date(2026, 12, 22)),
        ("2018 December 12 - City Council Meeting", "2023-05-23 10:49:15", date(2023, 5, 23)),
        ("Meetings of Dec 2, 2026 and Dec 3, 2026", "2026-12-04 10:00:00", date(2026, 12, 4)),
    ],
)
def test_vimeo_meeting_date_comes_from_the_title_when_near_the_upload(title, uploaded, expected):
    from scrapers.platforms.public_video import meetings_from_vimeo

    (meeting,) = meetings_from_vimeo([{"id": 1, "title": title, "upload_date": uploaded}], portal="user100351763")
    assert meeting.meeting_date == expected


def test_chicago_clerk_vimeo_is_registered():
    from scrapers.platforms.discover import registered_targets

    (target,) = registered_targets(state_code="IL", platforms=["vimeo"])
    assert (target.portal, target.jurisdiction_id) == ("user100351763", "chicago_1714000")


def _vimeo_read(answers: dict[str, httpx.Response], videos: list[dict], held: tuple[str, ...] = ()):
    """Read one Vimeo user with stand-in answers; returns the result and the paths asked for."""
    from scrapers.platforms.public_video import add_captions, read_portal

    asked: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        asked.append(req.url.path)
        if req.url.path.endswith("/videos.json"):
            return httpx.Response(200, json=videos)
        return answers[req.url.path]

    async def go():
        async with polite(handler) as http:
            result = await read_portal(http, url="https://vimeo.com/testville")
            await add_captions(http, result, held=held)
            return result

    return asyncio.run(go()), asked


def _vimeo_video(clip: int, day: str, **kw) -> dict:
    return {"id": clip, "title": "City Council", "upload_date": f"{day} 10:00:00", "embed_privacy": "anywhere", **kw}


def test_vimeo_captions_come_with_the_meeting_5919():
    auto = {"lang": "en-x-autogen", "url": "https://captions.vimeo.com/captions/1.vtt?expires=9&sig=x", "provenance": "ai_generated"}
    made = {"lang": "en", "url": "/texttrack/2.vtt?token=y"}
    spanish = {"lang": "es", "url": "https://captions.vimeo.com/captions/3.vtt"}
    vtt = "WEBVTT\n\n1\n00:47:32.379 --> 00:47:35.138\nAll right.\nThank you.\n\n2\n00:47:35.319 --> 00:47:38.619\nGood morning.\n"
    result, asked = _vimeo_read(
        {
            "/video/1/config": httpx.Response(200, json={"request": {"text_tracks": [spanish, auto]}}),
            "/captions/1.vtt": httpx.Response(200, text=vtt),
            "/video/2/config": httpx.Response(200, json={"request": {"text_tracks": [auto, made]}}),
            "/texttrack/2.vtt": httpx.Response(200, text=vtt),
            "/video/3/config": httpx.Response(200, json={"request": {"text_tracks": [spanish]}}),
            "/video/4/config": httpx.Response(200, json={"request": {}}),
        },
        [_vimeo_video(1, "2026-12-01"), _vimeo_video(2, "2026-12-02"), _vimeo_video(3, "2026-12-03"),
         _vimeo_video(4, "2026-12-04"), _vimeo_video(5, "2026-12-05", embed_privacy="whitelist")],
    )
    by_clip = {m.video_clip_id: m for m in result.meetings}
    cap = by_clip["1"].caption
    assert (cap.caption_source, cap.caption_url) == ("vimeo_vtt_auto", "https://captions.vimeo.com/captions/1.vtt")
    assert cap.raw_text == "All right. Thank you. Good morning."
    assert cap.cues[0].start == 2852.379
    assert by_clip["1"].transcription_status == "captions"
    assert by_clip["2"].caption.caption_source == "vimeo_vtt"
    assert by_clip["2"].caption.caption_url == "https://player.vimeo.com/texttrack/2.vtt"
    assert {by_clip[c].transcription_status for c in "345"} == {"queued_whisper"}
    assert "/video/5/config" not in asked


def test_vimeo_block_on_captions_stops_them_and_keeps_the_meetings_5919():
    result, asked = _vimeo_read(
        {"/video/2/config": httpx.Response(403)}, [_vimeo_video(1, "2026-12-01"), _vimeo_video(2, "2026-12-02")],
    )
    assert result.status == "ok" and len(result.meetings) == 2
    assert asked[-1] == "/video/2/config"


def test_vimeo_one_bad_video_does_not_stop_the_others_and_held_ones_are_not_asked_5919():
    vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nGood morning.\n"
    result, asked = _vimeo_read(
        {
            "/video/3/config": httpx.Response(410),
            "/video/1/config": httpx.Response(200, json={"request": {"text_tracks": [{"lang": "en", "url": "/t/1.vtt"}]}}),
            "/t/1.vtt": httpx.Response(200, text=vtt),
        },
        [_vimeo_video(1, "2026-12-01"), _vimeo_video(2, "2026-12-02"), _vimeo_video(3, "2026-12-03")],
        held=("vimeo:2",),
    )
    assert {m.video_clip_id for m in result.meetings if m.caption} == {"1"}
    assert "/video/2/config" not in asked


def test_vimeo_captions_are_read_after_every_list_5919():
    """A refusal on one video's captions stops Vimeo for the run, so no list may still be waiting."""
    from types import SimpleNamespace

    from scrapers.platforms.discover import PortalTarget
    from scrapers.platforms.run import read_targets

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path.endswith("/videos.json"):
            return httpx.Response(200, json=[_vimeo_video(1 if "one" in req.url.path else 2, "2026-12-01")])
        return httpx.Response(403)

    targets = [
        PortalTarget(platform="vimeo", portal=p, jurisdiction_id=p, state_code="AL", found_via="survey", url=f"https://vimeo.com/{p}")
        for p in ("one", "two")
    ]

    async def go():
        async with polite(handler) as http:
            return await read_targets(http, targets, SimpleNamespace(since=None, apply=False), None, concurrency=4)

    assert [(r.status, len(r.meetings)) for r in asyncio.run(go())] == [("ok", 1), ("ok", 1)]


def test_store_keeps_paid_transcripts_and_a_held_captions_status_5919():
    from scrapers.platforms.store import CAPTION_UPSERT, KEEP_CAPTIONS_STATUS

    assert CAPTION_UPSERT.endswith("WHERE bronze_platform_meeting_caption.caption_source <> 'vidnavigator'")
    assert "transcription_status = 'captions'" in KEEP_CAPTIONS_STATUS


def test_vimeo_missing_clip_is_empty_and_bare_user_is_not_an_archive_3237():
    """#3237: /api/v2/video/<id>.json HTTP 404 is a clip that is not public, not a reader failure.

    https://vimeo.com/user with no id is the account page. The 11 Dec crawl requested
    /api/v2/user/videos.json for it.
    """
    from scrapers.platforms.public_video import read_portal, vimeo_key

    assert vimeo_key("https://vimeo.com/user") is None
    assert vimeo_key("https://vimeo.com/user143987586") == "user143987586"
    seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        if req.url.path == "/robots.txt":
            return httpx.Response(404, text="nope")
        if req.url.path == "/api/v2/video/1197430098.json":
            return httpx.Response(404, text="not found")
        return httpx.Response(500, text="unexpected")

    async def go():
        async with polite(handler) as http:
            return await read_portal(http, url="https://vimeo.com/1197430098")

    result = run(go())
    assert result.status == "empty"
    assert result.detail == "video is not public"
    assert any(u.endswith("/api/v2/video/1197430098.json") for u in seen)


def test_novusagenda_is_dropped_from_the_crawl_3237():
    """#3237: NovusAGENDA hosts refuse the connection, so the crawl neither reads nor probes them."""
    from scrapers.platforms.public_portals import DROPPED, READABLE
    from scrapers.platforms.run import READABLE_PLATFORMS, history_targets

    assert "novusagenda" in DROPPED
    assert "novusagenda" not in READABLE
    assert "novusagenda" not in READABLE_PLATFORMS
    row = {
        "jurisdiction_id": "cape_coral",
        "state_code": "FL",
        "platform": "novusagenda",
        "url": "https://capecoral.novusagenda.com/",
        "data_center_site_id": None,
    }
    assert survey_targets([row]) == []
    targets, by_portal, unread = history_targets([row], "FL")
    assert targets == [] and by_portal == {} and unread == []


def test_survey_targets_pair_legistar_with_granicus_host():
    rows = [
        {"jurisdiction_id": "dakota_27037", "state_code": "MN", "platform": "granicus", "url": "https://dakota.granicus.com/", "data_center_site_id": "s1"},
        {"jurisdiction_id": "dakota_27037", "state_code": "MN", "platform": "legistar", "url": "https://dakota.legistar.com/", "data_center_site_id": "s1"},
        {"jurisdiction_id": "dakota_27037", "state_code": "MN", "platform": "legistar", "url": "https://dakota.legistar.com/", "data_center_site_id": "s2"},
        {"jurisdiction_id": "x_1", "state_code": "TX", "platform": "youtube", "url": "https://youtube.com/@x", "data_center_site_id": None},
        {"jurisdiction_id": "x_1", "state_code": "TX", "platform": "civicclerk", "url": "https://x.portal.civicclerk.com/", "data_center_site_id": None},
    ]
    targets = survey_targets(rows)
    assert [(t.platform, t.portal) for t in targets] == [
        ("civicclerk", "x.portal.civicclerk.com"),
        ("granicus", "dakota.granicus.com"),
        ("legistar", "dakota"),
    ]
    assert targets[0].url == "https://x.portal.civicclerk.com/"
    legistar = next(t for t in targets if t.platform == "legistar")
    assert legistar.granicus_host == "dakota.granicus.com" and legistar.data_center
    assert legistar_client_from_url("https://webapi.legistar.com/v1/fulton/events") == "fulton"


def test_probe_needs_api_and_a_calendar_page_naming_the_government():
    gov = Government("fulton_13121", "13121", "Fulton County", "GA", "Georgia", "county")
    c = Candidate(government=gov, data_center=True, extra_slugs=["fulton"])
    assert candidate_slugs(c)[:2] == ["fulton", "fultoncountyga"]

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.host == "webapi.legistar.com":
            client = req.url.path.split("/")[2]
            return httpx.Response(200, json=[{"BodyId": 1}]) if client in ("fulton", "fultoncountyga") else httpx.Response(500, json={"Message": "x", "ExceptionMessage": "LegistarConnectionString setting is not set up in InSite"})
        if req.url.host == "fulton.legistar.com":
            return httpx.Response(200, text="<title>Some City of Elsewhere - Calendar</title>", headers={"content-type": "text/html"})
        return httpx.Response(200, text="<title>Fulton County, Georgia - Calendar</title>", headers={"content-type": "text/html"})

    async def go():
        async with polite(handler) as http:
            return await probe_legistar(http, [c], target=5, max_probes=5)

    found, probed = run(go())
    assert probed == 1
    assert [(t.portal, t.found_via) for t in found] == [("fultoncountyga", "url_pattern")]


def test_store_rows_and_upsert_sql():
    m = PlatformMeeting(platform="granicus", meeting_uid="h:clip1", portal="h", meeting_date=date(2026, 1, 2),
                        title="Council\x00", video_url="https://h/MediaPlayer.php?clip_id=1",
                        caption=MeetingCaption("granicus_vtt", None, "vtt", "hi there", [CaptionCue(1.0, 2.0, "hi there")]))
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    row = meeting_row(m, now)
    # title, votes_json, has_captions, transcription_status (#633 inserted votes_json)
    assert row[6] == "Council" and row[18] is None and row[19] is True and row[20] == "captions"
    cap = caption_row(m, now)
    assert json.loads(cap[7]) == [{"start": 1.0, "duration": 2.0, "text": "hi there"}] and cap[8] == 1
    assert caption_row(PlatformMeeting("legistar", "a:1", "a"), now) is None
    sql = _upsert_sql("t", ("platform", "meeting_uid", "title"), ("platform", "meeting_uid"))
    assert sql.endswith("ON CONFLICT (platform, meeting_uid) DO UPDATE SET title = EXCLUDED.title")
    p = PortalResult("legistar", "a", "u", None, status="not_configured")
    assert portal_row(p, now)[7] == "not_configured"


def test_store_rows_repair_lone_surrogates_3302():
    """One half-emoji used to stop the whole crawl (UnicodeEncodeError in execute_values)."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    pair, lone = "\ud83d\ude00", "\ud83d"  # a split 😀, and half of one
    m = PlatformMeeting(platform="legistar", meeting_uid="j:1", portal="j", title=f"Council {lone}",
                        agenda_text=f"Item 4 {pair} zoning\x00", raw={"Name": f"x{lone}"}, votes_json=[{"v": lone}],
                        caption=MeetingCaption("granicus_vtt", None, "vtt", f"hi {lone}", [CaptionCue(1.0, 2.0, lone)]))
    row, cap = meeting_row(m, now), caption_row(m, now)
    for v in (*row, *cap):
        if isinstance(v, str):
            v.encode("utf-8")  # raises on any surrogate left
    assert row[6] == "Council \ufffd" and row[16] == "Item 4 \U0001f600 zoning"
    assert json.loads(row[-2]) == {"Name": "x\ufffd"} and json.loads(row[18]) == [{"v": "\ufffd"}]
    assert cap[6] == "hi \ufffd" and json.loads(cap[7])[0]["text"] == "\ufffd"


def test_store_rows_drop_nul_inside_json_3305():
    """A NUL inside a JSON value was dumped as the escape \\u0000, which jsonb refuses ("unsupported Unicode escape")."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    m = PlatformMeeting(platform="legistar", meeting_uid="j:2", portal="j", title="Council",
                        raw={"Na\x00me": ["a\x00b", {"c": "d\x00"}]}, votes_json=[{"v": "yes\x00"}],
                        caption=MeetingCaption("granicus_vtt", None, "vtt", "hi", [CaptionCue(1.0, 2.0, "x\x00y")]))
    row, cap = meeting_row(m, now), caption_row(m, now)
    for v in (*row, *cap):
        if isinstance(v, str):
            assert "\\u0000" not in v and "\x00" not in v
    assert json.loads(row[-2]) == {"Name": ["ab", {"c": "d"}]} and json.loads(row[18]) == [{"v": "yes"}]
    assert json.loads(cap[7])[0]["text"] == "xy"


def test_official_site_link_carries_the_state():
    from scrapers.platforms.discover import official_site_names_state

    ga = Government("fulton_13121", "13121", "Fulton County", "GA", "Georgia", "county")
    oh = Government("fulton_39051", "39051", "Fulton County", "OH", "Ohio", "county")
    html = '<a href="https://www.fultoncountyga.gov/">Home</a><a href="https://granicus.com/">x</a>'
    assert official_site_names_state(html, ga) is True
    assert official_site_names_state(html, oh) is False
    mn = Government("dakota_27037", "27037", "Dakota County", "MN", "Minnesota", "county")
    assert official_site_names_state('<a href="https://www.co.dakota.mn.us/x">', mn) is True


def test_swagit_bare_host_reads_view_pages_not_the_demo_home_5113():
    """#5113: a bare Swagit host answers with a 2014 demo listing; the linked view page is the real one."""
    from scrapers.platforms.public_portals import _read_swagit

    home = '<a href="/videos/1">Sept 9, 2014 Demo</a><a href="/views/214/city-council">Council</a>'
    view = '<a href="/videos/405753">March 2, 2026 Regular Meeting</a>'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=view if request.url.path.startswith("/views/") else home)

    meetings = run(_read_swagit(polite(handler), "https://garlandtx.new.swagit.com/", None, "TX"))
    assert [m.video_clip_id for m in meetings] == ["405753"]


def test_swagit_view_page_is_read_directly_and_bare_host_without_views_still_reads_5113():
    from scrapers.platforms.public_portals import _read_swagit

    view = '<a href="/videos/405753">March 2, 2026 Regular Meeting</a>'
    meetings = run(_read_swagit(polite(lambda r: httpx.Response(200, text=view)),
                                "https://garlandtx.new.swagit.com/views/214", None, "TX"))
    assert [m.video_clip_id for m in meetings] == ["405753"]
    meetings = run(_read_swagit(polite(lambda r: httpx.Response(200, text=view)),
                                "https://garlandtx.new.swagit.com/", None, "TX"))
    assert [m.video_clip_id for m in meetings] == ["405753"]


def test_swagit_survey_keeps_the_view_address_5113():
    from scrapers.discovery.meeting_source_fingerprints import classify_url

    assert classify_url("https://garlandtx.new.swagit.com/views/214/city-council")[1] == \
        "https://garlandtx.new.swagit.com/views/214"
    assert classify_url("https://garlandtx.new.swagit.com/videos/9")[1] == "https://garlandtx.new.swagit.com/"
