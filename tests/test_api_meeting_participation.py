"""Tests for meeting participation API helpers and endpoints (#4934)."""

from datetime import date

import asyncpg
import pytest

from api.routes.town_upcoming_meetings import fetch_participation, shape_participation


class _FakeConn:
    def __init__(self, row=None, exc=None):
        self._row = row
        self._exc = exc

    async def fetchrow(self, sql, jid):
        if self._exc is not None:
            raise self._exc
        return self._row


TUSCALOOSA_ROW = {
    "meetings_page_url": "https://www.tuscaloosa.com/meetings",
    "meeting_notice_url": "https://assets.caboosecms.com/media/15606892_meetings-notice-12142026---12182026-revised.pdf?1797358295",
    "in_person_instructions": "Citizens can attend meetings in-person to speak.",
    "venue_address": "Tuscaloosa City Hall, 2230 7th Street, Tuscaloosa, AL 35401",
    "parking_instructions": "Free visitor parking is provided in the Intermodal Facility.",
    "written_comment_accepted": True,
    "written_comment_email": "cityclerk@tuscaloosa.com",
    "written_comment_url": None,
    "written_comment_instructions": "Submit a written comment by emailing cityclerk@tuscaloosa.com.",
    "supplemental_info_instructions": "Submit supplemental info by noon the day before.",
    "public_comment_rules": "Each citizen has five minutes to speak.",
    "broadcast_info": "Comcast Channel 20, Facebook, and YouTube",
    "facebook_url": "https://www.facebook.com/TuscaloosaCity/",
    "youtube_url": "https://www.youtube.com/@TuscaloosaCityAL",
    "source_url": "https://www.tuscaloosa.com/meetings",
    "checked_date": date(2026, 12, 20),
}


def test_shape_participation_formats_date():
    got = shape_participation(TUSCALOOSA_ROW)
    assert got is not None
    assert got.written_comment_accepted is True
    assert got.written_comment_email == "cityclerk@tuscaloosa.com"
    assert got.facebook_url == "https://www.facebook.com/TuscaloosaCity/"
    assert got.youtube_url == "https://www.youtube.com/@TuscaloosaCityAL"
    assert got.checked_date == "2026-12-20"


@pytest.mark.asyncio
async def test_fetch_participation_returns_row():
    available, got = await fetch_participation(_FakeConn(row=TUSCALOOSA_ROW), "tuscaloosa_0177256")
    assert available is True
    assert got is not None
    assert got.venue_address == "Tuscaloosa City Hall, 2230 7th Street, Tuscaloosa, AL 35401"


@pytest.mark.asyncio
async def test_fetch_participation_handles_missing_table():
    available, got = await fetch_participation(
        _FakeConn(exc=asyncpg.exceptions.UndefinedTableError("missing")),
        "tuscaloosa_0177256",
    )
    assert available is False
    assert got is None


@pytest.mark.asyncio
async def test_fetch_participation_handles_no_row():
    available, got = await fetch_participation(_FakeConn(row=None), "unknown_0000000")
    assert available is True
    assert got is None
