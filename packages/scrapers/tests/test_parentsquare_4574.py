"""Unit tests for the ParentSquare Smart Sites board file reader (#4574)."""

from __future__ import annotations

from datetime import date

import pytest

from scrapers.platforms import doctext, parentsquare


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.pdf",
            ("10747", "may_12_2025_agenda.pdf"),
        ),
        (
            "https://files.smartsites.parentsquare.com/5904/minutes_2-17-26.pdf",
            ("5904", "minutes_2-17-26.pdf"),
        ),
        ("https://files.smartsites.parentsquare.com/13213", None),
        ("https://www.parentsquare.com/feeds/12345", None),
        ("https://parentsquare.com/agenda_2026.pdf", None),
        ("http://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.pdf", None),
        ("https://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.docx", None),
        ("https://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.pdf?token=abc", None),
    ],
)
def test_parse_file_url_enforces_narrow_allowlist(url: str, expected: tuple[str, str] | None) -> None:
    assert parentsquare.parse_file_url(url) == expected


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("may_12_2025_agenda.pdf", "agenda"),
        ("2-3-26_regular_meeting_minutes.pdf", "minutes"),
        ("sc_minutes_from_june_4_2025.pdf", "minutes"),
        ("may_12_2025_agenda_and_minutes.pdf", None),
        ("student_directory_2025_agenda.pdf", None),
        ("handbook_2025.pdf", None),
        ("newsletter_may_2025.pdf", None),
        ("sc_meeting_packet_9-2-2026.pdf", None),
        ("roster_minutes_2026.pdf", None),
    ],
)
def test_classify_filename_rejects_student_and_non_meeting_files(filename: str, expected: str | None) -> None:
    assert parentsquare.classify_filename(filename) == expected


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("may_12_2025_agenda.pdf", date(2025, 5, 12)),
        ("2-3-26_regular_meeting_minutes.pdf", date(2026, 2, 3)),
        ("minutes_2-17-26.pdf", date(2026, 2, 17)),
        ("sc_minutes_from_june_4_2025.pdf", date(2025, 6, 4)),
        ("agenda_050924.pdf", date(2024, 5, 9)),
        ("agenda_20260415.pdf", None),
        ("agenda_no_date.pdf", None),
        ("agenda_may_1_2025_and_may_2_2025.pdf", None),
    ],
)
def test_extract_meeting_date(filename: str, expected: date | None) -> None:
    assert parentsquare.extract_meeting_date(filename) == expected


def test_meetings_from_links_groups_agenda_and_minutes_and_filters_scope() -> None:
    rows = [
        {
            "jurisdiction_id": "adrian_isd",
            "state_code": "TX",
            "kind": "meeting_documents",
            "url": "https://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.pdf",
        },
        {
            "jurisdiction_id": "adrian_isd",
            "state_code": "TX",
            "kind": "meeting_documents",
            "url": "https://files.smartsites.parentsquare.com/10747/5-12-25_minutes.pdf",
        },
        {
            "jurisdiction_id": "adrian_isd",
            "state_code": "TX",
            "kind": "meeting_documents",
            "url": "https://files.smartsites.parentsquare.com/10747/may_10_2021_agenda.pdf",
        },
        {
            "jurisdiction_id": "adrian_isd",
            "state_code": "TX",
            "kind": "directory",
            "url": "https://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.pdf",
        },
        {
            "jurisdiction_id": "adrian_isd",
            "state_code": "TX",
            "kind": "meeting_documents",
            "url": "https://www.parentsquare.com/feeds/10747",
        },
        {
            "jurisdiction_id": "adrian_isd",
            "state_code": "TX",
            "kind": "meeting_documents",
            "url": "https://files.smartsites.parentsquare.com/10747/student_handbook_2025_agenda.pdf",
        },
    ]
    meetings, counts = parentsquare.meetings_from_links(rows, since=date(2025, 1, 1))
    assert len(meetings) == 1
    m = meetings[0]
    assert m.platform == "parentsquare"
    assert m.portal == "files.smartsites.parentsquare.com/10747"
    assert m.meeting_uid == "files.smartsites.parentsquare.com/10747:2025-05-12"
    assert m.meeting_date == date(2025, 5, 12)
    assert m.agenda_url == "https://files.smartsites.parentsquare.com/10747/may_12_2025_agenda.pdf"
    assert m.minutes_url == "https://files.smartsites.parentsquare.com/10747/5-12-25_minutes.pdf"
    assert counts["kept_files"] == 2
    assert counts["skipped_before_since"] == 1
    assert counts["skipped_kind"] == 1
    assert counts["skipped_url"] == 1
    assert counts["skipped_filename_kind"] == 1


def test_parentsquare_registered_in_doctext_platforms() -> None:
    assert "parentsquare" in doctext.PLATFORMS
