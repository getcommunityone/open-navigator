"""#3100: town meeting recordings are told from their titles by rules, erring toward "not a town meeting"."""

from __future__ import annotations

import pytest
from ingestion.meetings.town_meeting import (
    OPEN,
    REPRESENTATIVE,
    is_town_meeting,
    main,
    town_meeting_form,
)


@pytest.mark.parametrize(
    "title",
    [
        "2025 Annual Town Meeting - Session 2",
        "Special Town Meeting 10/21/2024",
        "Fall Town Meeting",
        "Adjourned Annual Town Meeting, Night 3",
        "TOWN MEETING 2023",
        "Town of Lexington - Annual Town Meeting",
    ],
)
def test_open_town_meetings(title: str) -> None:
    assert town_meeting_form(title) == OPEN


@pytest.mark.parametrize(
    "title",
    [
        "Representative Town Meeting 3/4/25",
        "RTM Regular Meeting - March 2025",
        "Town Meeting Members Association Warrant Briefing",  # a briefing: not a meeting
    ],
)
def test_representative_or_briefing(title: str) -> None:
    want = None if "Briefing" in title else REPRESENTATIVE
    assert town_meeting_form(title) == want


@pytest.mark.parametrize(
    "title",
    [
        "Town Hall Meeting with Senator Smith",
        "Congressman Jones Virtual Town Meeting",
        "Select Board Meeting - Town Meeting Room",
        "Finance Committee - Town Meeting Warrant Review",
        "Pre-Town Meeting Information Session",
        "Town Council Meeting 1/5/25",
        "Board of Selectmen at Town Hall",
        "smartmeeting rtm recap",  # lower-case rtm is not a representative town meeting
        "",
        None,
    ],
)
def test_not_town_meetings(title: str | None) -> None:
    assert town_meeting_form(title) is None
    assert not is_town_meeting(title)


def test_cli_classifies_titles(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["Annual Town Meeting", "Town Hall Forum"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("open") and out[1].startswith("-")


@pytest.mark.parametrize(
    ("title", "want"),
    [
        # #3882 review: real meetings that mention a venue, a committee or an official
        ("Annual Town Meeting held at the High School Forum", OPEN),
        ("Annual Town Meeting - Mayor Smith opens", OPEN),
        ("Special Town Meeting - Governor Healey remarks", OPEN),
        ("Annual Town Meeting 2024 - Finance Committee Report", OPEN),
        ("Special Town Meeting - Town Hall Auditorium", OPEN),
        ("Annual Town Meeting at Town Hall", OPEN),
        ("Representative Town Meeting Nov 2024 Representative Meeting", REPRESENTATIVE),
        ("Representative Town Meeting - Representative Districts", REPRESENTATIVE),
        ("Representative Town Meeting (RTM) Session 4", REPRESENTATIVE),
        ("Rep. Town Meeting, Night 2", REPRESENTATIVE),
        ("Town Meeting - Day 2", OPEN),
        # not town meetings
        ("Rep. Smith town meeting", None),
        ("Senator Markey Town Meeting", None),
        ("Representative Smith town meeting", None),
        ("School Committee - Town Meeting Article 12", None),
        ("Town Meeting TV", None),
        ("Special Town Meeting Warrant Hearing", None),
        ("Town Meeting Day 2025 Budget Forum", None),
    ],
)
def test_review_cases(title: str, want: str | None) -> None:
    assert town_meeting_form(title) == want
