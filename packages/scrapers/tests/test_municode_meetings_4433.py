"""Municode Meetings: the portal reader and the portal sweep (#4433)."""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from scrapers.discovery import municode_sweep as sweep
from scrapers.discovery.municode_sweep import Guess, Place
from scrapers.platforms import municode
from scrapers.platforms.http import PoliteClient, _public_meeting_host

FIXTURE = Path(__file__).parent / "fixtures" / "platforms" / "municode_kingsport_tn.html"
PORTAL = "https://kingsport-tn.municodemeetings.com/"
KINGSPORT = Place("kingsport_4739560", "Kingsport", "TN", "city", "4739560", 55415)


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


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
    assert with_minutes and all(_host(r.minutes_url) == "mccmeetings.blob.core.usgovcloudapi.net" for r in with_minutes)
    with_agenda = [r for r in rows if r.agenda_url]
    assert with_agenda and all("MEET-Agenda-" in r.agenda_url or "MEET-Packet-" in r.agenda_url for r in with_agenda)
    assert any(r.raw.get("packet_url") for r in rows)
    # The bot-checked text copies on meetings.municode.com are never kept.
    for r in rows:
        for url in (r.agenda_url, r.minutes_url, r.detail_url, *r.raw.values()):
            assert not url or _host(url) != "meetings.municode.com"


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
    # Bladensburg, MD is a town by law and a city in our data: both endings are tried.
    labelled_city = Place("bladensburg", "Bladensburg", "MD", "city")
    assert any(g.host == "bladensburgtown-md.municodemeetings.com" for g in sweep.guesses(labelled_city))
    calumet = Place("calumet", "Calumet City", "IL", "city")
    hosts = {g.host: g.kind for g in sweep.guesses(calumet)}
    assert hosts["calumetcity-il.municodemeetings.com"] == "exact"
    # "City" dropped is still the place's name, but another place may own it: judged like a first word.
    assert hosts["calumet-il.municodemeetings.com"] == "first_word"
    indy = Place("indianapolis", "Indianapolis city (balance)", "IN", "city")
    assert {g.host: g.kind for g in sweep.guesses(indy)}["indianapolis-in.municodemeetings.com"] == "exact"


def _page(code: str | None) -> str:
    link = f'<a href="https://mccmeetings.blob.core.usgovcloudapi.net/{code.lower()}-pubu/MEET-Agenda-1.pdf">' if code else ""
    return f"<html><title>Agendas/Minutes | Municode Portal</title>{link}</html>"


def test_judge_accepts_kingsport_by_address_and_client_code():
    index = sweep.name_index([KINGSPORT])
    result, code, _ = sweep.judge(KINGSPORT, Guess("kingsport-tn.municodemeetings.com", "exact"), _html(), index)
    assert (result, code) == ("found", "KINGSPRTTN")


def test_client_codes_seen_on_known_portals_fit():
    for name, st, kind, code in [
        ("Kingsport", "TN", "city", "KINGSPRTTN"), ("Bartonville", "TX", "city", "BRTNVLLETX"),
        ("Crest Hill", "IL", "city", "CRESTHILL"), ("Walton County", "GA", "county", "WALTONCO"),
        ("Mount Vernon", "TX", "city", "MTVERNONTX"), ("Kronenwetter", "WI", "city", "KRNWTRWI"),
        ("Lake Forest Park", "WA", "city", "LKFRSTPKWA"), ("Tinton Falls", "NJ", "city", "TINTON"),
    ]:
        assert sweep.code_fits(code, Place("x", name, st, kind)), (name, code)
    assert not sweep.code_fits("KINGSPRTTN", Place("x", "Kingston", "TN", "city"))


def test_exact_guess_stands_on_the_address_even_with_an_odd_code():
    """Hendersonville, NC's code is HVLNC and Frostburg, MD's is FRSTBRGMA: the address still says whose it is."""
    place = Place("frostburg", "Frostburg", "MD", "city", population=6000)
    result, _, why = sweep.judge(place, Guess("frostburg-md.municodemeetings.com", "exact"), _page("FRSTBRGMA"),
                                 sweep.name_index([place]))
    assert result == "found" and "doesn't fit" in why


def test_shared_name_goes_to_the_place_with_a_population():
    city = Place("watertown_city", "Watertown", "WI", "city", population=22000)
    town = Place("watertown_town", "Watertown", "WI", "town")
    index = sweep.name_index([city, town])
    guess = Guess("watertown-wi.municodemeetings.com", "exact")
    assert sweep.judge(city, guess, _page("WATERTWNWI"), index)[0] == "found"
    assert sweep.judge(town, guess, _page("WATERTWNWI"), index)[0] == "ambiguous"
    # The town's own typed address competes only with towns of that name.
    assert sweep.judge(town, Guess("watertowntown-wi.municodemeetings.com", "exact"), _page(None), index)[0] == "found"
    twin = Place("watertown_2", "Watertown", "WI", "city", population=500)
    index = sweep.name_index([city, twin])
    assert sweep.judge(city, guess, _page("WATERTWNWI"), index)[0] == "ambiguous"


def test_not_a_meeting_list_is_rejected():
    result, _, _ = sweep.judge(KINGSPORT, Guess("kingsport-tn.municodemeetings.com", "exact"), "<html>parked</html>",
                               sweep.name_index([KINGSPORT]))
    assert result == "rejected"


def test_first_word_guess_needs_a_fitting_client_code():
    place = Place("fortx", "Fort Example", "TX", "city")
    guess = Guess("fort-tx.municodemeetings.com", "first_word")
    index = sweep.name_index([place])
    assert sweep.judge(place, guess, _page(None), index)[0] == "rejected"
    assert sweep.judge(place, guess, _page("KINGSPRTTN"), index)[0] == "rejected"
    assert sweep.judge(place, guess, _page("FTEXAMPLETX"), index)[0] == "found"


def test_a_plain_name_portal_never_goes_to_two_places():
    """Review of #4438: Calumet City and a town called Calumet must not both get calumet-il."""
    city = Place("calumet_city", "Calumet City", "IL", "city", population=36000)
    town = Place("calumet_town", "Calumet", "IL", "town")
    index = sweep.name_index([city, town])
    guess = Guess("calumet-il.municodemeetings.com", "first_word")
    assert sweep.judge(city, guess, _page(None), index)[0] == "rejected"  # no client code to back it
    results = {p.jurisdiction_id: sweep.judge(p, guess, _page("CALUMETIL"), index)[0] for p in (city, town)}
    assert list(results.values()).count("found") <= 1


def test_no_answer_is_an_error_not_a_miss(monkeypatch):
    """A timeout or reset is not "no portal": the place is not recorded as checked (review of #4438)."""
    async def silent(host, timeout=0):
        return None

    monkeypatch.setattr(sweep, "handshake", silent)

    async def go():
        async with PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500))),
                                use_vpn_bypass=False) as http:
            return await sweep.check_place(KINGSPORT, http, sweep.Pacer(0), sweep.name_index([KINGSPORT]))

    out = asyncio.run(go())
    assert out.result == "error"


def test_handshake_turned_down_is_a_miss(monkeypatch):
    async def refused(host, timeout=0):
        return False

    monkeypatch.setattr(sweep, "handshake", refused)

    async def go():
        async with PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500))),
                                use_vpn_bypass=False) as http:
            return await sweep.check_place(KINGSPORT, http, sweep.Pacer(0), sweep.name_index([KINGSPORT]))

    out = asyncio.run(go())
    assert out.result == "none" and len(out.tried) == len(sweep.guesses(KINGSPORT))


def test_a_full_page_with_a_linkless_row_still_reads_the_next_page():
    """Review of #4438: the page size counts the table's rows, not the meetings kept from them."""
    html = _html()
    first = html.index('<td class="views-field views-field-view-node"')
    end = html.index("</td>", first) + len("</td>")
    stripped = html[:first] + '<td class="views-field views-field-view-node"></td>' + html[end:]
    assert municode.table_rows(stripped) == 25
    assert municode.table_rows(_html()) == 25


def test_places_on_other_vendors_are_checked_only_when_asked_and_last():
    """#4492: a place on Legistar can still keep meetings on Municode; it is checked with --include-other-vendors."""
    plain = Place("a", "Alpha", "TN", "city", population=100)
    on_legistar = Place("b", "Beta", "TN", "city", population=90000)
    on_municode = Place("c", "Gamma", "TN", "city", population=5000)
    platforms = {"b": {"legistar"}, "c": {"municode_meetings"}}
    every = [plain, on_legistar, on_municode]
    assert [p.jurisdiction_id for p in sweep.select_places(every, platforms)] == ["a"]
    assert [p.jurisdiction_id for p in sweep.select_places(every, platforms, include_other_vendors=True)] == ["a", "b"]
    assert sweep.select_places(every, platforms, states=["GA"], include_other_vendors=True) == []


def _portal_client(handler):
    return lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)


def _robots_only(min_interval_s: float = 0) -> PoliteClient:
    def robots(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="User-agent: *\nDisallow: /admin/\n")

    return PoliteClient(httpx.AsyncClient(transport=httpx.MockTransport(robots)), min_interval_s=min_interval_s,
                        use_vpn_bypass=False)


def test_a_portal_that_redirects_to_the_city_is_retired_not_a_block(monkeypatch):
    """#4506: Sandpoint's portal redirects to sandpointidaho.gov, which answered 403. That is not Municode's answer."""
    async def yes(host, timeout=0):
        return True

    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        return httpx.Response(301, headers={"location": "http://www.sandpointidaho.gov/meetings"})

    monkeypatch.setattr(sweep, "handshake", yes)
    monkeypatch.setattr(sweep, "_no_redirect_client", _portal_client(handler))
    place = Place("sandpoint", "Sandpoint", "ID", "city", population=9000)

    async def go():
        async with _robots_only() as http:
            return await sweep.check_place(place, http, sweep.Pacer(0), sweep.name_index([place]))

    out = asyncio.run(go())
    assert out.result == "rejected" and _host((out.detail or "").split()[-1]) == "www.sandpointidaho.gov"
    assert all(_host(u).endswith(".municodemeetings.com") for u in asked)  # the city's site is never fetched


def test_a_portal_that_refuses_us_is_blocked_for_that_place_only(monkeypatch):
    async def yes(host, timeout=0):
        return True

    monkeypatch.setattr(sweep, "handshake", yes)
    monkeypatch.setattr(sweep, "_no_redirect_client", _portal_client(lambda r: httpx.Response(403, text="no")))

    async def go():
        async with _robots_only() as http:
            return await sweep.check_place(KINGSPORT, http, sweep.Pacer(0), sweep.name_index([KINGSPORT]))

    assert asyncio.run(go()).result == "blocked"
    assert sweep.MAX_BLOCKS_IN_A_ROW == 3


def test_a_live_portal_page_is_judged(monkeypatch):
    async def yes(host, timeout=0):
        return True

    monkeypatch.setattr(sweep, "handshake", yes)
    monkeypatch.setattr(sweep, "_no_redirect_client", _portal_client(
        lambda r: httpx.Response(200, text=_html(), headers={"content-type": "text/html"})))

    async def go():
        async with _robots_only() as http:
            return await sweep.check_place(KINGSPORT, http, sweep.Pacer(0), sweep.name_index([KINGSPORT]))

    out = asyncio.run(go())
    assert (out.result, out.client_code) == ("found", "KINGSPRTTN")
