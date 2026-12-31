"""Tests for the jurisdiction meeting-documents API route.

Covers the in-Python grouping logic (the route fetches flat rows and groups them
without jsonb_agg, since the asyncpg pool has no JSONB codec) and confirms the
route is registered at the expected /api path.
"""

from __future__ import annotations

from datetime import date

import pytest

from api.routes.jurisdiction_meeting_documents import (
    _group_meeting_documents,
    _normalize_jurisdiction_type,
    board_name,
)


def _row(doc_date, body_name, document_type, document_url, source, event_meeting_id):
    return {
        "doc_date": doc_date,
        "body_name": body_name,
        "document_type": document_type,
        "document_url": document_url,
        "source": source,
        "event_meeting_id": event_meeting_id,
    }


def test_group_two_meetings_agenda_before_minutes():
    """Two (date, body) groups, each with agenda+minutes, group correctly."""
    d1 = date(2026, 1, 15)
    d2 = date(2025, 12, 4)
    # Pre-sorted as the SQL ORDER BY would deliver: date DESC, body ASC,
    # agenda(0) before minutes(1).
    rows = [
        _row(d1, "City Council", "agenda", "http://x/a1.pdf", "suiteone", None),
        _row(d1, "City Council", "minutes", "http://x/m1.pdf", "suiteone", 8013),
        _row(d2, "Zoning Board", "agenda", "http://x/a2.pdf", "civicclerk", None),
        _row(d2, "Zoning Board", "minutes", "http://x/m2.pdf", "civicclerk", None),
    ]

    groups = _group_meeting_documents(rows)

    assert len(groups) == 2

    g1 = groups[0]
    assert g1.doc_date == d1
    assert g1.body_name == "City Council"
    # event_meeting_id is the first non-null among the group's rows.
    assert g1.event_meeting_id == 8013
    assert [d.document_type for d in g1.documents] == ["agenda", "minutes"]
    assert g1.documents[0].document_url == "http://x/a1.pdf"

    g2 = groups[1]
    assert g2.doc_date == d2
    assert g2.body_name == "Zoning Board"
    # Orphan-only group: no doc matched an analyzed meeting.
    assert g2.event_meeting_id is None
    assert [d.document_type for d in g2.documents] == ["agenda", "minutes"]

    total_docs = sum(len(g.documents) for g in groups)
    assert total_docs == 4


def test_group_empty_rows():
    assert _group_meeting_documents([]) == []


def test_route_registered_at_api_path():
    from api.main import app

    paths = set(app.openapi().get("paths", {}).keys()) | {
        getattr(r, "path", None) or getattr(r, "path_format", None) for r in app.routes
    }
    assert "/api/jurisdiction/{jurisdiction_id}/meeting-documents" in paths


def test_normalize_jurisdiction_type():
    import pytest
    from fastapi import HTTPException

    assert _normalize_jurisdiction_type(None) is None
    assert _normalize_jurisdiction_type("  ") is None
    assert _normalize_jurisdiction_type("city") == "municipality"
    assert _normalize_jurisdiction_type("municipality") == "municipality"
    assert _normalize_jurisdiction_type("county") == "county"
    assert _normalize_jurisdiction_type("school_district") == "school_district"
    with pytest.raises(HTTPException) as exc:
        _normalize_jurisdiction_type("planet")
    assert exc.value.status_code == 400


@pytest.mark.parametrize(
    ("title", "code", "source", "name"),
    [
        ("Zoning Board of Adjustments Meeting", "zoning_board", "civicclerk", "Zoning Board of Adjustments Meeting"),
        ("Special Called Meeting of Urban Redevelopment Agency", "council", "civicclerk", "Special Called Meeting of Urban Redevelopment Agency"),
        ("2:30 p.m. Public Projects Committee", "projects", "suiteone", "Public Projects Committee"),
        ("Event, Human Rights Commission on 2026-05-07 6:45 PM", None, "granicus", "Human Rights Commission"),
        ("Meeting Body, City Council", "council", "granicus", "City Council"),
        ("Meeting Type, City Council", "council", "granicus", "City Council"),
        ("Download Agenda PDF", None, "own_website", None),
        ("10-24-2016_exphtml", None, "swagit", None),
        ("Agenda 2018-09-24 — City Council Meeting — City Council", "council", "scraped_meetings", "Council"),
        (None, "community_development", "suiteone", "Community development"),
        (None, None, "civicplus_agenda_center", None),
    ],
)
def test_board_name_is_the_towns_own_never_our_code_5714(title, code, source, name):
    assert board_name({"meeting_title": title, "body_name": code, "source": source}) == name


def test_one_meeting_listed_with_and_without_the_word_meeting_is_one_group_5714():
    def row(title, code, kind, url):
        return {**_row(date(2026, 12, 15), code, kind, url, "civicclerk", None), "meeting_title": title}

    groups = _group_meeting_documents([
        row("City Council", "council", "agenda", "https://a.gov/1"),
        row("Urban Redevelopment Agency", "council", "agenda", "https://a.gov/2"),
        row("City Council Meeting", "council", "minutes", "https://a.gov/3"),
    ])
    assert [(g.body_name, [d.document_url for d in g.documents]) for g in groups] == [
        ("City Council", ["https://a.gov/1", "https://a.gov/3"]),
        ("Urban Redevelopment Agency", ["https://a.gov/2"]),
    ]


def test_a_saved_copy_says_so_and_a_file_we_cannot_draw_opens_where_it_is_5880():
    saved = "https://web.archive.org/web/20260201000000"
    groups = _group_meeting_documents([
        _row(date(2026, 1, 5), "council", "agenda", f"{saved}if_/https://a.gov/agenda.pdf", "web_archive", None),
        _row(date(2026, 1, 5), "council", "minutes", f"{saved}/https://a.gov/minutes.doc", "web_archive", None),
        _row(date(2026, 1, 5), "council", "minutes", "https://a.gov/minutes.docx", "own_website", None),
    ])
    label = "The government's own website, saved by archive.org"
    assert [(d.opens_here, d.source_label) for d in groups[0].documents] == [
        (True, label), (False, label), (False, "The government's own website"),
    ]
