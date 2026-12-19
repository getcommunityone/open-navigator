"""Unit tests for BoardBook and eBoard / Simbli readers (#4575).

Snippets match real public HTML from Amboy CUSD #272 (BoardBook org 1276) and
Albany Unified School District (Simbli site 36030672), fetched 2026-12-19.
"""

from __future__ import annotations

from datetime import date

import pytest

from scrapers.platforms import boardbook, discover, doctext, eboard, run

BOARDBOOK_HTML = """
<html><body>
  <h2>Amboy CUSD #272 Meetings</h2>
  <table class="table table-striped" id="PublicMeetingsTable">
    <tr class="header"><th>Meeting</th><th>Meeting Location</th><th>Details</th></tr>
    <tr class="row-for-board">
      <td>
        <div>December 17, 2026 at 6:30 PM - Regular Meeting</div>
        <div class="margin-top-10"><b class="important-page-text">Meeting Type:</b> Regular</div>
      </td>
      <td>
        <div>
          <span id="location10420-782675-description">Central School Gym</span><br/>
          <span id="location10420-782675-line1">30 E Provost Street</span><br/>
          <span id="location10420-782675-csz">Amboy, IL 61310</span>
        </div>
      </td>
      <td>
        <ul>
          <li><a href="/Public/PublicNotice/1276?meeting=782675">Public Notice</a></li>
          <li><a href="/Public/Agenda/1276?meeting=782675">Agenda</a></li>
          <li><a href="/Public/Minutes/1276?meeting=782675">Minutes</a></li>
          <li><a href="/Public/DownloadAgenda/1276?meeting=782675">Download Agenda</a></li>
          <li><a href="/Public/DownloadMinutes/1276?meeting=782675">Download Minutes</a></li>
          <li><a href="/Public/FileViewer/1276?meeting=782675">Viewer</a></li>
        </ul>
      </td>
    </tr>
    <tr class="row-for-board">
      <td>
        <div>January 21, 2027 at 6:30 PM - Regular Meeting</div>
        <div class="margin-top-10"><b class="important-page-text">Meeting Type:</b> Regular</div>
      </td>
      <td><div><span id="location10420-790001-description">District Office</span></div></td>
      <td>
        <ul>
          <li><a href="/Public/Agenda/1276?meeting=790001">Agenda</a></li>
        </ul>
      </td>
    </tr>
    <tr class="row-for-board">
      <td><div>November 17, 2024 at 6:30 PM - Old Meeting</div></td>
      <td></td>
      <td><ul><li><a href="/Public/DownloadAgenda/1276?meeting=111111">Disallowed Only</a></li></ul></td>
    </tr>
  </table>
</body></html>
"""

EBOARD_HTML = """
<html><head><title>Meetings Listing | Albany Unified School District</title></head><body>
  <table>
    <tr><th>Date - Time</th><th>Meeting Title</th><th>Minutes</th><th>Meeting Type</th></tr>
    <tr>
      <td><span id="ContentPlaceHolder1_MeetingGrid_sptxt_0_0">12/15/2026 - 06:00 PM</span></td>
      <td>
        <a id="ContentPlaceHolder1_MeetingGrid_lnk_0_1"
           onclick='javascript:return ViewMeeting("36030672","76698","1","0","P",event);'
           href="javascript:void(0);">Regular Meeting &amp; Annual Board Reorganization</a>
      </td>
      <td>
        <a id="ContentPlaceHolder1_MeetingGrid_lnk_0_2"
           onclick='javascript:return ViewMinutes("36030672","76698","UNPUBLISHED","0","P","0",event);'
           href="javascript:void(0);">UnPublished</a>
      </td>
      <td><span>Board of Education Regular Meeting</span></td>
    </tr>
    <tr>
      <td><span>11/10/2026 - 06:30 PM</span></td>
      <td>
        <a onclick='javascript:return ViewMeeting("36030672","76697","1","0","P",event);'
           href="javascript:void(0);">Board of Education Regular Meeting</a>
      </td>
      <td>
        <a onclick='javascript:return ViewMinutes("36030672","76697","PUBLISHED","0","P","0",event);'
           href="javascript:void(0);">Published</a>
      </td>
      <td><span>Board of Education Regular Meeting</span></td>
    </tr>
    <tr>
      <td><span>10/10/2026 - 06:00 PM</span></td>
      <td>
        <a onclick='javascript:return ViewMeeting("36030672","99999","0","0","P",event);'
           href="javascript:void(0);">Draft Unpublished Meeting</a>
      </td>
      <td></td>
      <td><span>Board of Education Regular Meeting</span></td>
    </tr>
    <tr>
      <td><span>09/01/2026 - 06:00 PM</span></td>
      <td>
        <a onclick='javascript:return ViewMeeting("12345678","88888","1","0","P",event);'
           href="javascript:void(0);">Other District Row</a>
      </td>
      <td></td>
      <td><span>Other</span></td>
    </tr>
  </table>
</body></html>
"""


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1276", "1276"),
        ("https://meetings.boardbook.org/Public/Organization/1276", "1276"),
        ("https://meetings.boardbook.org/Public/Agenda/888?meeting=123", "888"),
        ("https://example.com/Public/Organization/1276", None),
        ("https://meetings.boardbook.org/Public/DownloadAgenda/1276", None),
    ],
)
def test_boardbook_org_id(raw: str, expected: str | None) -> None:
    assert boardbook.org_id(raw) == expected


def test_boardbook_parse_respects_robots_and_keeps_upcoming() -> None:
    meetings = boardbook.parse_meetings(
        BOARDBOOK_HTML,
        org="1276",
        since=date(2025, 1, 1),
        jurisdiction_id="amboy_cusd_272",
        state_code="IL",
    )
    assert len(meetings) == 2  # disallowed-only row dropped
    first, upcoming = meetings
    assert first.platform == "boardbook"
    assert first.meeting_uid == "meetings.boardbook.org/1276:782675"
    assert first.meeting_date == date(2026, 12, 17)
    assert first.meeting_time == "6:30 PM"
    assert first.title == "Regular Meeting"
    assert first.body_name == "Amboy CUSD #272"
    assert first.location == "Central School Gym, 30 E Provost Street, Amboy, IL 61310"
    assert first.agenda_url == "https://meetings.boardbook.org/Public/Agenda/1276?meeting=782675"
    assert first.minutes_url == "https://meetings.boardbook.org/Public/Minutes/1276?meeting=782675"
    assert first.detail_url == "https://meetings.boardbook.org/Public/PublicNotice/1276?meeting=782675"
    assert upcoming.meeting_date == date(2027, 1, 21)
    assert upcoming.minutes_url is None
    for m in meetings:
        for u in (m.agenda_url, m.minutes_url, m.detail_url):
            if u:
                assert "/DownloadAgenda/" not in u
                assert "/DownloadMinutes/" not in u
                assert "/FileViewer/" not in u


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("36030672", "36030672"),
        ("https://simbli.eboardsolutions.com/SB_Meetings/SB_MeetingListing.aspx?S=36030672", "36030672"),
        ("https://simbli.eboardsolutions.com/Index.aspx?S=36031390", "36031390"),
        ("https://simbli.eboardsolutions.com/SB_ePolicy/SB_PolicyOverview.aspx?S=12225", "12225"),
        ("https://example.com/SB_Meetings/SB_MeetingListing.aspx?S=36030672", None),
        ("https://simbli.eboardsolutions.com/Index.aspx", None),
    ],
)
def test_eboard_site_id(raw: str, expected: str | None) -> None:
    assert eboard.site_id(raw) == expected


def test_eboard_parse_filters_unpublished_and_other_sites() -> None:
    meetings = eboard.parse_meetings(
        EBOARD_HTML,
        sid="36030672",
        since=date(2025, 1, 1),
        jurisdiction_id="albany_usd",
        state_code="CA",
    )
    assert len(meetings) == 2
    nov, dec = meetings
    assert nov.platform == "eboard"
    assert nov.meeting_date == date(2026, 11, 10)
    assert nov.meeting_time == "06:30 PM"
    assert nov.agenda_url == "https://simbli.eboardsolutions.com/SB_Meetings/ViewMeeting.aspx?S=36030672&MID=76697"
    assert nov.minutes_url == "https://simbli.eboardsolutions.com/SB_Meetings/ViewMeeting.aspx?S=36030672&MID=76697&T=1"
    assert dec.meeting_date == date(2026, 12, 15)
    assert dec.title == "Regular Meeting & Annual Board Reorganization"
    assert dec.body_name == "Board of Education Regular Meeting"
    assert dec.minutes_url is None  # UNPUBLISHED


def test_platforms_registered_in_doctext_run_and_discover() -> None:
    assert "boardbook" in doctext.PLATFORMS
    assert "eboard" in doctext.PLATFORMS
    assert "boardbook" in run.READABLE_PLATFORMS
    assert "eboard" in run.READABLE_PLATFORMS
    targets = discover.survey_targets(
        [
            {
                "jurisdiction_id": "amboy_cusd_272",
                "state_code": "IL",
                "platform": "boardbook",
                "url": "https://meetings.boardbook.org/Public/Organization/1276",
                "data_center_site_id": None,
            },
            {
                "jurisdiction_id": "albany_usd",
                "state_code": "CA",
                "platform": "eboard",
                "url": "https://simbli.eboardsolutions.com/SB_Meetings/SB_MeetingListing.aspx?S=36030672",
                "data_center_site_id": None,
            },
        ]
    )
    assert [(t.platform, t.portal) for t in targets] == [
        ("boardbook", "meetings.boardbook.org/1276"),
        ("eboard", "simbli.eboardsolutions.com/36030672"),
    ]
