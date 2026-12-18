"""Municode Meetings: the portal reader and the portal sweep (#4433)."""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import date
from pathlib import Path

import httpx
from scrapers.discovery import municode_sweep as sweep
from scrapers.discovery.municode_sweep import Guess, Place
from scrapers.platforms import municode
from scrapers.platforms.http import PoliteClient, _public_meeting_host

FIXTURE = Path(__file__).parent / "fixtures" / "platforms" / "municode_kingsport_tn.html"
PORTAL = "https://kingsport-tn.municodemeetings.com/"
KINGSPORT = Place("kingsport_4739560", "Kingsport", "TN", "city", "4739560", 55415)


def _html() -> str:
    return FIXTURE.read_text()


def test_municodemeetings_is_a_public_meeting_host():
    assert _public_meeting_host("https://kingsport-tn.municodemeetings.com/?page=3")
    assert _public_meeting_host("https://meetings.municode.com/x")
    assert not _public_meeting_host("https://municodemeetings.example.com/")


def test_rows_carry_date_name_and_files():
    rows = municode.meetings_from_municode(_html(), PORTAL, jurisdiction_id="kingsport_4739560", state_code="TN")
    assert len(rows) == 25
    m = next(r for r in rows if r.detail_url and r.detail_url.endswith("/board-mayor-and-aldermen-business-meeting-84"))
    assert m.meeting_date == date(2027, 1, 12) and m.meeting_time == "19:00"
    assert m.title == "BOARD OF MAYOR AND ALDERMEN BUSINESS MEETING"
    assert m.platform == "municode_meetings" and m.portal == "kingsport-tn.municodemeetings.com"
    assert m.body_name is None  # not on the page; never guessed
    with_minutes = [r for r in rows if r.minutes_url]
    assert with_minutes and all("mccmeetings.blob.core.usgovcloudapi.net" in r.minutes_url for r in with_minutes)
    with_agenda = [r for r in rows if r.agenda_url]
    assert with_agenda and all("MEET-Agenda-" in r.agenda_url or "MEET-Packet-" in r.agenda_url for r in with_agenda)
    assert any(r.raw.get("packet_url") for r in rows)
    # The bot-checked text copies on meetings.municode.com are never kept.
    for r in rows:
        for url in (r.agenda_url, r.minutes_url, r.detail_url, *r.raw.values()):
            assert not url or "meetings.municode.com" not in url


def test_meeting_uid_is_the_old_link_reader_id():
    """Same id scheme as the generic reader gave these rows, so a re-read updates them."""
    import hashlib

    rows = municode.meetings_from_municode(_html(), PORTAL)
    for r in rows:
        if r.detail_url:
            assert r.meeting_uid == f"kingsport-tn.municodemeetings.com:{hashlib.md5(r.detail_url.encode()).hexdigest()[:16]}"
    assert len({r.meeting_uid for r in rows}) == len(rows)


def test_since_drops_older_rows():
    rows = municode.meetings_from_municode(_html(), PORTAL, since=date(2026, 12, 1))
    assert rows and all(r.meeting_date >= date(2026, 12, 1) for r in rows if r.meeting_date)


def test_video_link_marks_a_video_without_an_address():
    rows = municode.meetings_from_municode(_html(), PORTAL)
    videos = [r for r in rows if r.has_video]
    assert videos and all(r.video_url is None and r.transcription_status == "video_url_unknown" for r in videos)


def test_client_code_and_list_check():
    assert municode.client_code(_html()) == "KINGSPRTTN"
    assert municode.is_meeting_list(_html())
    assert not municode.is_meeting_list("<html><title>Site not found</title></html>")


def test_read_meetings_pages_until_an_empty_page():
    empty = "<html><title>Agendas/Minutes | Municode Portal</title><table></table></html>"
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /admin/\n")
        page = request.url.params.get("page")
        return httpx.Response(200, text=_html() if page in (None, "1") else empty, headers={"content-type": "text/html"})

    async def go():
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        async with PoliteClient(client, min_interval_s=0, use_vpn_bypass=False) as http:
            return await municode.read_meetings(http, "kingsport-tn.municodemeetings.com")

    meetings = asyncio.run(go())
    # Page 1 repeats page 0 here, so the read stops there rather than adding copies.
    assert len(meetings) == 25
    assert [u for u in asked if "robots" not in u] == [PORTAL, PORTAL + "?page=1"]


def test_guesses_follow_known_portal_names():
    assert [g.host for g in sweep.guesses(KINGSPORT)][:1] == ["kingsport-tn.municodemeetings.com"]
    county = Place("huerfano", "Huerfano County", "CO", "county")
    assert [g.host for g in sweep.guesses(county)] == [
        "huerfanocounty-co.municodemeetings.com", "huerfanoco-co.municodemeetings.com"]
    town = Place("bladensburg", "Bladensburg", "MD", "town")
    assert "bladensburgtown-md.municodemeetings.com" in [g.host for g in sweep.guesses(town)]
    calumet = Place("calumet", "Calumet City", "IL", "city")
    hosts = {g.host: g.kind for g in sweep.guesses(calumet)}
    assert hosts["calumetcity-il.municodemeetings.com"] == "exact"
    assert hosts["calumet-il.municodemeetings.com"] == "exact"  # "City" is not part of the name


def test_judge_accepts_kingsport_by_address_and_client_code():
    counts = sweep.name_counts([KINGSPORT])
    result, code, _ = sweep.judge(KINGSPORT, Guess("kingsport-tn.municodemeetings.com", "exact"), _html(), counts)
    assert (result, code) == ("found", "KINGSPRTTN")


def test_judge_rejects_another_places_portal_and_flags_shared_names():
    other = Place("kingston", "Kingston", "TN", "city")
    result, _, why = sweep.judge(other, Guess("kingston-tn.municodemeetings.com", "exact"), _html(), Counter())
    assert result == "rejected" and "KINGSPRTTN" in why
    twin = Place("kingsport_town", "Kingsport", "TN", "town")
    counts = sweep.name_counts([KINGSPORT, twin])
    result, _, _ = sweep.judge(KINGSPORT, Guess("kingsport-tn.municodemeetings.com", "exact"), _html(), counts)
    assert result == "ambiguous"
    result, _, _ = sweep.judge(KINGSPORT, Guess("x-tn.municodemeetings.com", "exact"), "<html>parked</html>", Counter())
    assert result == "rejected"


def test_first_word_guess_needs_a_client_code():
    place = Place("fortx", "Fort Example", "TX", "city")
    page = "<html><title>Agendas/Minutes | Municode Portal</title></html>"
    result, _, _ = sweep.judge(place, Guess("fort-tx.municodemeetings.com", "first_word"), page, Counter())
    assert result == "rejected"
