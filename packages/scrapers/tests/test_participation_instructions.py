"""Tests for meeting participation page extraction and weekly notice PDF parsing (#4934)."""

from scrapers.platforms.participation_instructions import (
    extract_participation_instructions,
    parse_meeting_notice_pdf_text,
)

TUSCALOOSA_PDF_TEXT = """
Committee Meeting Schedule

DATE  TIME LOCATION

Mon., 12/14 Planning and Zoning Commission 5:00 p.m. Council Chamber

Tues., 12/15 District 5 Special Election Canvassing Meeting 12:00 p.m. Council Chamber
 District 5 Swearing in Ceremony 1:00 p.m. Council Chamber
 Pre-Council Briefing  1:30 p.m.   Daugherty Room
 Public Projects Committee  2:30 p.m. Daugherty Room
 Finance Committee  3:00 p.m.  Daugherty Room
 Administration and Policy Committee 3:30 p.m. Daugherty Room
 Community Development Committee  4:00 p.m. Daugherty Room
 City Council Meeting  5:00 p.m.  Council Chamber

Wed., 12/16 Zoning Board of Adjustments 5:00 p.m. Council Chamber

Thurs., 12/17 Personnel Board Meeting 11:00 a.m. Annex I Conference Room


Parking & Entry: Free visitor parking is provided in the Intermodal Facility (parking deck) at
2230 7th Street. Access City Hall through the 4th-floor skywalk entrance to Security.
"""

TUSCALOOSA_HTML = """
<html>
<body>
  <h1>Public Meetings</h1>
  <p><a href="//assets.caboosecms.com/media/15606892_meetings-notice-12142026---12182026-revised.pdf?1797358295">Meetings Notice</a></p>
  <p>The City broadcasts all public meetings on Comcast Channel 20, <a href="https://www.facebook.com/TuscaloosaCity/">Facebook</a> and <a href="https://www.youtube.com/@TuscaloosaCityAL">YouTube</a>.</p>
  <h3>During the meeting, in person</h3>
  <p>Citizens can attend meetings in-person to speak. An appointment is not required. Committee Meetings are held in the Daugherty Conference Room at City Hall. Council meetings are held in Council Chambers at City Hall.</p>
  <p>Tuscaloosa City Hall is located in downtown Tuscaloosa at 2230 7th Street. Please park in the free downtown parking deck and enter the crosswalk into City Hall from the fourth floor.</p>
  <h3>In advance by written comment</h3>
  <p>Submit a written comment by emailing <a href="mailto:cityclerk@tuscaloosa.com">cityclerk@tuscaloosa.com</a>. Written comments will be distributed to the Council Members prior to the next scheduled meeting and kept on record.</p>
  <h3>Supplemental Information</h3>
  <p>To provide supplemental information (PowerPoint, handouts, pictures, etc.), please submit the information via email to cityclerk@tuscaloosa.com no later than noon the day before the meeting. External flash drives are not accepted.</p>
</body>
</html>
"""


def test_parse_tuscaloosa_notice_pdf():
    url = "https://assets.caboosecms.com/media/15606892_meetings-notice-12142026---12182026-revised.pdf?1797358295"
    schedule = parse_meeting_notice_pdf_text(TUSCALOOSA_PDF_TEXT, source_url=url)
    assert len(schedule.meetings) == 11
    assert schedule.meetings[0].meeting_date == "2026-12-14"
    assert schedule.meetings[0].body_name == "Planning and Zoning Commission"
    assert schedule.meetings[0].meeting_time == "5:00 p.m."
    assert schedule.meetings[0].location == "Council Chamber"

    # Continuation line inherits Tues., 12/15
    council = [m for m in schedule.meetings if m.body_name == "City Council Meeting"]
    assert len(council) == 1
    assert council[0].meeting_date == "2026-12-15"
    assert council[0].meeting_time == "5:00 p.m."
    assert council[0].location == "Council Chamber"

    assert schedule.meetings[-1].meeting_date == "2026-12-17"
    assert schedule.meetings[-1].location == "Annex I Conference Room"

    assert schedule.parking_instructions is not None
    assert "Intermodal Facility" in schedule.parking_instructions
    assert "4th-floor skywalk" in schedule.parking_instructions


def test_extract_tuscaloosa_meetings_page():
    got = extract_participation_instructions(TUSCALOOSA_HTML, "https://www.tuscaloosa.com/meetings")
    assert got.meeting_notice_url == (
        "https://assets.caboosecms.com/media/15606892_meetings-notice-12142026---12182026-revised.pdf?1797358295"
    )
    assert got.written_comment_accepted is True
    assert got.written_comment_email == "cityclerk@tuscaloosa.com"
    assert "distributed to the Council Members" in (got.written_comment_instructions or "")
    assert "Daugherty Conference Room" in (got.in_person_instructions or "")
    assert "free downtown parking deck" in (got.parking_instructions or "")
    assert "flash drives are not accepted" in (got.supplemental_info_instructions or "")
    assert got.facebook_url == "https://www.facebook.com/TuscaloosaCity/"
    assert got.youtube_url == "https://www.youtube.com/@TuscaloosaCityAL"


def test_extract_empty_page_invents_nothing():
    got = extract_participation_instructions("<html><body><h1>Meetings</h1><p>Welcome.</p></body></html>", "https://example.gov/meetings")
    assert got.meeting_notice_url is None
    assert got.written_comment_accepted is None
    assert got.written_comment_email is None
    assert got.written_comment_url is None
    assert got.written_comment_instructions is None
    assert got.in_person_instructions is None
    assert got.parking_instructions is None


def test_extract_rejects_spoofed_social_hosts():
    html = """
    <html><body>
      <a href="https://evil.example/facebook.com/City">Facebook</a>
      <a href="https://notyoutube.com/@City">YouTube</a>
    </body></html>
    """
    got = extract_participation_instructions(html, "https://example.gov/meetings")
    assert got.facebook_url is None
    assert got.youtube_url is None


def test_extract_mailto_inside_li_and_leaf_div():
    html = """
    <html><body>
      <nav><a href="/home">Submit a written comment about nav noise</a></nav>
      <h2>Public Comment</h2>
      <ul>
        <li>Written comments may be emailed to <a href="mailto:CityClerk@Example.gov?subject=Public%20Comment">the City Clerk</a> before noon.</li>
      </ul>
      <div>Comments are read into the official record.</div>
      <footer>
        <p>Submit a written comment footer noise webmaster@example.gov</p>
        <a href="https://www.facebook.com/sharer/sharer.php?u=https://example.gov">Facebook</a>
        <a href="https://www.facebook.com/CityOfExample/">Facebook</a>
        <a href="https://www.youtube.com/watch?v=abc123">YouTube</a>
        <a href="https://www.youtube.com/@CityOfExample">YouTube</a>
      </footer>
    </body></html>
    """
    got = extract_participation_instructions(html, "https://example.gov/public-comment")
    assert got.written_comment_accepted is True
    assert got.written_comment_email == "cityclerk@example.gov"
    assert "nav noise" not in (got.written_comment_instructions or "")
    assert "footer noise" not in (got.written_comment_instructions or "")
    assert got.facebook_url == "https://www.facebook.com/CityOfExample/"
    assert got.youtube_url == "https://www.youtube.com/@CityOfExample"


def test_extract_ignores_placeholder_emails():
    html = '<html><body><h2>Written Comment</h2><p>Email example@example.com for help.</p></body></html>'
    got = extract_participation_instructions(html, "https://form.jotform.com/12345")
    assert got.written_comment_email is None
    assert got.written_comment_accepted is None
