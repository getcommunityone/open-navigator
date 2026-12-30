"""PrimeGov portals: the public meeting lists, their documents and their refusals (#5748). Offline.

``fixtures/platforms/primegov_lists.json`` holds answers saved on 2026-12-30 from San Antonio, Cambridge and Palo Alto,
trimmed to the fields the reader uses.
"""

from __future__ import annotations

import asyncio
import itertools
import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from scrapers.platforms import discover, http, primegov, public_portals, run

FIXTURE = json.loads(
    (
        Path(__file__).parent / "fixtures" / "platforms" / "primegov_lists.json"
    ).read_text("utf-8")
)
HOST = "sanantonio.primegov.com"
BASE = f"https://{HOST}"
TODAY = date(2026, 12, 30)
# PrimeGov's robots.txt, whole: it lets no agent in, search engines included.
ROBOTS = "User-agent: *\r\nDisallow: /"


@pytest.fixture(autouse=True)
def _no_pause(monkeypatch):
    monkeypatch.setattr(http, "_MIN_INTERVAL_S_BY_VENDOR", {})


def _parse(events, **kw):
    kw.setdefault("today", TODAY)
    return primegov.parse_meetings(
        events, host=HOST, jurisdiction_id="san_antonio_4865000", state_code="TX", **kw
    )


def _file(template_id: int, output_type: int = 1) -> str:
    return f"{BASE}/Public/CompiledDocument?meetingTemplateId={template_id}&compileOutputType={output_type}"


_ids = itertools.count(100)


def _doc(name: str, output_type: int = 1, **extra) -> dict:
    return {
        "id": next(_ids),
        "templateId": 70,
        "templateName": name,
        "compileOutputType": output_type,
        "link": None,
        **extra,
    }


def _event(event_id: int = 1, **extra) -> dict:
    return {
        "id": event_id,
        "dateTime": "2026-12-01T18:00:00",
        "title": "Council",
        "documentList": [],
        **extra,
    }


def test_a_past_meeting_has_its_date_title_files_and_video():
    zoning = _parse(FIXTURE["archived"])[0]
    assert (zoning.meeting_date, zoning.meeting_time) == (date(2026, 1, 12), "01:00 PM")
    assert (zoning.title, zoning.body_name, zoning.location) == (
        "Zoning Board of Adjustment Meeting",
        None,
        "1901 South Alamo",
    )
    assert zoning.meeting_uid == f"{HOST}:8493" and zoning.portal == HOST
    assert zoning.agenda_url == _file(
        61635
    )  # the PDF, not the HTML page of the same template
    assert zoning.minutes_url == _file(61636)
    assert zoning.detail_url == f"{BASE}/Portal/Meeting?meetingTemplateId=61635"
    assert zoning.video_url == "https://sanantoniotx.new.swagit.com/videos/371697"
    assert (
        zoning.transcription_status == "queued_whisper" and not zoning.raw["isCanceled"]
    )


def test_an_upcoming_meeting_keeps_its_agenda_and_has_no_video():
    (m,) = _parse(FIXTURE["upcoming"])
    assert (
        m.meeting_date == date(2027, 1, 5)
        and m.agenda_url == _file(72937)
        and m.minutes_url is None
    )
    assert m.video_url is None and m.transcription_status == "no_video"


def test_a_meeting_with_no_files_is_still_listed():
    bare = next(
        m for m in _parse(FIXTURE["archived"]) if m.meeting_uid.endswith(":8526")
    )
    assert (bare.agenda_url, bare.minutes_url, bare.video_url) == (None, None, None)
    assert (
        bare.title == "Planning Commission Special Meeting"
        and bare.detail_url == f"{BASE}/public/portal"
    )


def test_an_html_only_agenda_links_the_page():
    airport = next(
        m for m in _parse(FIXTURE["archived"]) if m.meeting_uid.endswith(":8566")
    )
    assert (
        airport.agenda_url
        == f"{BASE}/Portal/Meeting?meetingTemplateId=62180"
        == airport.detail_url
    )


def test_english_comes_first_and_a_packet_is_not_the_agenda():
    session = next(
        m for m in _parse(FIXTURE["archived"]) if m.meeting_uid.endswith(":8460")
    )
    assert session.agenda_url == _file(61396)


def test_a_cancelled_meeting_is_marked_and_its_notice_is_no_agenda():
    (cancelled,) = [m for m in _parse(FIXTURE["archived"]) if m.raw["isCanceled"]]
    assert cancelled.meeting_uid.endswith(":9218") and cancelled.agenda_url is None
    (spelled_once,) = _parse(FIXTURE["cancelation"])
    assert spelled_once.raw["isCanceled"] and spelled_once.title.startswith(
        "Planning & Transportation Commission"
    )


@pytest.mark.parametrize(
    "title,documents,cancelled",
    [
        ("Planning Commission - Cancelled", [], True),
        ("Cancellation of the June meeting", [], True),
        ("Planning Commission", [_doc("Notice of Cancellation")], True),
        ("Planning Commission", [_doc("HTML Notice of Cancelation", 3)], True),
        ("Planning Commission (subject to cancellation)", [_doc("Agenda")], False),
    ],
)
def test_the_words_that_mark_a_cancelled_meeting(title, documents, cancelled):
    (m,) = _parse([_event(title=title, documentList=documents)])
    assert m.raw["isCanceled"] is cancelled


@pytest.mark.parametrize(
    "documents,agenda,minutes",
    [
        (
            [
                _doc("Packet"),
                _doc("Notice of Cancellation"),
                _doc("Final Actions"),
                _doc("Quorum of the Committee"),
            ],
            None,
            None,
        ),
        ([_doc("Agenda", 2), _doc("Minutes", 2)], None, None),  # Word only
        (
            [_doc("HTML Agenda", 3, templateId=1), _doc("Agenda", templateId=2)],
            _file(2),
            None,
        ),
        (
            [_doc("Supplemental Agenda", templateId=1), _doc("Agenda", templateId=2)],
            _file(2),
            None,
        ),
        (
            [_doc("Agenda", templateId=1), _doc("Amended Agenda", templateId=2)],
            _file(2),
            None,
        ),
        (
            [_doc("Agenda Packet", templateId=1), _doc("Agenda", templateId=2)],
            _file(2),
            None,
        ),
        (
            [_doc("Agenda en espanol", templateId=1), _doc("Agenda", templateId=2)],
            _file(2),
            None,
        ),
        (
            [_doc("Draft Minutes", templateId=1), _doc("Minutes", templateId=2)],
            None,
            _file(2),
        ),
        (
            [
                _doc("Action Minutes", templateId=1),
                _doc("Summary Minutes", templateId=2),
            ],
            None,
            _file(2),
        ),
    ],
)
def test_a_document_is_an_agenda_or_minutes_only_by_its_name(
    documents, agenda, minutes
):
    (m,) = _parse([_event(documentList=documents)])
    assert (m.agenda_url, m.minutes_url) == (agenda, minutes)


def test_summary_minutes_beat_action_minutes_and_a_youtube_link_is_mended():
    (m,) = _parse(FIXTURE["youtube_and_minutes"])
    assert m.minutes_url == _file(18356)
    assert m.video_url == "https://youtube.com/watch?v=05pSXKBa9sU&feature=share"
    assert m.title == "Policy & Services Committee Special Meeting"


def test_a_live_stream_page_is_not_a_recording():
    (m,) = _parse(FIXTURE["live_page"])
    assert (
        m.video_url is None and not m.has_video and m.transcription_status == "no_video"
    )
    assert m.raw["livePageUrl"] == "https://cambridgema.v3.swagit.com/events/49829"


def test_a_video_dated_after_today_is_not_a_recording():
    event = _event(
        dateTime="2027-01-05T10:00:00",
        videoUrl="https://youtube.com/watch?v=abc",
        isShowVideoIcon=True,
    )
    assert _parse([event])[0].video_url is None
    assert _parse([event], today=date(2027, 1, 6))[0].video_url


def test_document_addresses_follow_the_portals_own_script():
    assert (
        primegov.document_url(HOST, _doc("Agenda", link="https://example.gov/a.pdf"))
        == "https://example.gov/a.pdf"
    )
    assert (
        primegov.document_url(HOST, _doc("Agenda", link="/files/a.pdf"))
        == f"{BASE}/files/a.pdf"
    )
    assert primegov.document_url(HOST, _doc("Vote Summary", id=7, templateId=0)) == (
        f"{BASE}/Public/CompiledDocument?compiledMeetingDocumentFileId=7&compileOutputType=1"
    )
    assert primegov.document_url(
        HOST, _doc("HTML Agenda", 3, id=7, templateId=None)
    ) == (f"{BASE}/Portal/Meeting?compiledMeetingDocumentFileId=7")


def test_a_meeting_in_both_lists_is_one_meeting_with_the_files_of_both():
    (m,) = _parse(
        [
            _event(documentList=[_doc("Agenda", id=1, templateId=1)]),
            _event(documentList=[_doc("Minutes", id=2, templateId=2)]),
        ]
    )
    assert (m.agenda_url, m.minutes_url) == (_file(1), _file(2))


def _portal(
    lists: dict, *, since=date(2026, 1, 1), url=f"{BASE}/public/portal", robots=ROBOTS
):
    """Read one portal through the real client; ``lists`` maps 'upcoming' or a year to events or a response."""
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=robots)
        key = request.url.params.get("year") or (
            "login" if request.url.path == "/login" else "upcoming"
        )
        asked.append(key)
        answer = lists.get(key, [])
        return (
            answer
            if isinstance(answer, httpx.Response)
            else httpx.Response(200, json=answer)
        )

    async def read():
        transport = httpx.MockTransport(handler)
        client = httpx.AsyncClient(transport=transport, follow_redirects=True)
        async with http.PoliteClient(
            client, min_interval_s=0, use_vpn_bypass=False
        ) as polite:
            return await public_portals.read_portal(
                polite,
                platform="primegov",
                url=url,
                since=since,
                jurisdiction_id="san_antonio_4865000",
                state_code="TX",
            )

    return asyncio.run(read()), asked


def test_a_portal_is_read_from_its_upcoming_list_and_each_year_since():
    result, asked = _portal(
        {"upcoming": FIXTURE["upcoming"], "2026": FIXTURE["archived"]},
        since=date(2025, 6, 1),
    )
    this_year = date.today().year
    assert asked == ["upcoming", *(str(y) for y in range(this_year, 2024, -1))]
    assert (
        result.status == "ok"
        and result.portal == HOST
        and result.portal_url == f"{BASE}/public/portal"
    )
    assert len(result.meetings) == 6 and all(
        m.jurisdiction_id == "san_antonio_4865000" for m in result.meetings
    )


def test_since_drops_older_meetings():
    result, _ = _portal({"2026": FIXTURE["archived"]}, since=date(2026, 2, 1))
    assert {m.meeting_uid.rsplit(":", 1)[1] for m in result.meetings} == {"9218"}


def test_a_year_with_no_meetings_is_empty_not_an_error():
    result, asked = _portal({})
    assert result.status == "empty" and result.meetings == [] and "2026" in asked


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(403, text="Forbidden"),
        httpx.Response(429, text="Too Many Requests"),
        httpx.Response(
            200, html="<title>Just a moment...</title><div id='cf-challenge'></div>"
        ),
        httpx.Response(302, headers={"location": "/login?returnUrl=%2F"}),
    ],
)
def test_a_refusal_stops_the_portal_at_once(answer):
    result, asked = _portal(
        {"upcoming": answer, "login": httpx.Response(200, html="<p>Sign in</p>")}
    )
    assert result.status == "blocked" and result.meetings == []
    assert [a for a in asked if a != "login"] == ["upcoming"]


def test_an_answer_that_is_not_a_list_is_an_error():
    result, _ = _portal({"upcoming": httpx.Response(200, text="<p>maintenance</p>")})
    assert result.status == "error" and "not JSON" in result.detail


def test_the_vendors_own_help_site_is_never_asked():
    result, asked = _portal({}, url="https://support.primegov.com/")
    assert result.status == "not_configured" and asked == []


def test_only_the_public_record_is_read_past_a_robots_txt_that_shuts_everyone_out():
    parser = http.parse_robots(f"{BASE}/robots.txt", 200, ROBOTS)
    assert http.robots_allows(
        parser, f"{BASE}/api/v2/PublicPortal/ListUpcomingMeetings", http.ROBOT_NAME
    )
    assert http.robots_allows(
        parser,
        f"{BASE}/api/v2/PublicPortal/ListArchivedMeetings?year=2026",
        http.ROBOT_NAME,
    )
    # The agendas and minutes the lists link (owner, 2026-12-30).
    for path in ("Public/CompiledDocument?meetingTemplateId=7&compileOutputType=1", "Portal/Meeting?meetingTemplateId=7"):
        assert http.robots_allows(parser, f"{BASE}/{path}", http.ROBOT_NAME)
    assert not http.robots_allows(parser, f"{BASE}/Portal/MeetingEditor", http.ROBOT_NAME)
    assert not http.robots_allows(parser, f"{BASE}/public/portal", http.ROBOT_NAME)
    assert not http.robots_allows(parser, f"{BASE}/login", http.ROBOT_NAME)
    other = "https://x.granicus.com/api/v2/PublicPortal/ListUpcomingMeetings"
    assert not http.robots_allows(parser, other, http.ROBOT_NAME)
    lookalike = "https://notprimegov.com/api/v2/PublicPortal/ListUpcomingMeetings"
    assert not http.robots_allows(parser, lookalike, http.ROBOT_NAME)


def test_the_pace_is_two_seconds_or_the_crawl_delay(monkeypatch):
    monkeypatch.undo()  # the real floor
    polite = http.PoliteClient(httpx.AsyncClient(), min_interval_s=0.75)
    assert (
        polite._interval(HOST) == 2.0
        and polite._interval("dakota.granicus.com") == 0.75
    )
    polite._robots[BASE] = http.parse_robots(
        f"{BASE}/robots.txt", 200, "User-agent: *\nCrawl-delay: 10"
    )
    assert polite._interval(HOST) == 10


@pytest.mark.parametrize(
    "value,tenant",
    [
        ("sanantonio", "sanantonio"),
        ("https://SanAntonio.primegov.com/public/portal", "sanantonio"),
        ("portal-miamibeachfl.primegov.com", "portal-miamibeachfl"),
        ("support.primegov.com", None),
        ("https://example.com/sanantonio", None),
        ("", None),
    ],
)
def test_tenant(value, tenant):
    assert primegov.tenant(value) == tenant


def test_wiring(monkeypatch):
    seen = []

    class _Stop(Exception):
        pass

    async def capture(_http, targets, *a, **k):
        seen.extend(targets)
        raise _Stop

    monkeypatch.setattr(run, "read_targets", capture)
    with pytest.raises(_Stop):
        asyncio.run(
            run.run(
                run.build_parser().parse_args(["--primegov-tenant", "sanantonio"]), None
            )
        )
    (manual,) = seen
    assert (manual.platform, manual.portal, manual.url) == (
        "primegov",
        HOST,
        f"{BASE}/public/portal",
    )

    rows = [
        {
            "jurisdiction_id": "san_antonio_4865000",
            "state_code": "TX",
            "platform": "primegov",
            "url": f"{BASE}/public/portal",
            "data_center_site_id": None,
        }
    ]
    (surveyed,) = discover.survey_targets(rows)
    assert surveyed.portal == HOST and "primegov" in discover.LANDED_PLATFORMS
    other = discover.PortalTarget("primegov", "longbeach.primegov.com", None, "CA")
    assert [len(g) for g in run.group_by_host([surveyed, other])] == [
        2
    ]  # one portal at a time across the vendor


def test_a_document_read_keeps_the_vendors_pace_too(monkeypatch):
    monkeypatch.undo()  # the real floor
    from scrapers.platforms.doctext import PoliteFetcher

    waits: list[float] = []

    class Gone:
        def get(self, url, **kwargs):
            return httpx.Response(304, request=httpx.Request("GET", url))

    for host, least in (("https://a.primegov.com", 2.0), ("https://a.granicus.com", 1.0)):
        waits.clear()
        fetcher = PoliteFetcher(Gone(), min_interval=1.0, sleep=waits.append, clock=lambda: 100.0)
        fetcher.get(f"{host}/x"), fetcher.get(f"{host}/y")
        assert waits == [least]
