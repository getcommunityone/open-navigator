"""The vendor portal sweep (#4448): guesses, judging and the stop rules, with saved answers and no network."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path

import httpx
import pytest
from scrapers.discovery import vendor_sweep as vs
from scrapers.discovery.municode_sweep import Guess, Place, name_index

FIXTURES = Path(__file__).parent / "fixtures" / "platforms"
EVENTS = json.loads((FIXTURES / "civicclerk_events_tuscaloosaal.json").read_text())
ROBOTS = "User-agent: *\nAllow: /\nUser-agent: GPTBot\nDisallow: /\n"


def tenants(place: Place) -> list[str]:
    return [g.host for g in vs.civicclerk_guesses(place)]


def test_guesses_follow_known_tenant_names():
    assert tenants(Place("a", "Abbeville", "LA", "city")) == ["abbevillela"]
    assert tenants(Place("b", "Adams County", "WA", "county")) == ["adamscowa", "adamscountywa"]
    assert tenants(Place("c", "Ascension Parish", "LA", "county")) == ["ascensioncola", "ascensioncountyla", "ascensionparishla"]
    assert tenants(Place("d", "Agawam Town", "MA", "city")) == ["agawamtownma", "agawamma"]
    # Every guess carries the state, so a portal can't be another state's place of the same name.
    for p in (Place("e", "Madison", "AL", "city"), Place("f", "Madison County", "MO", "county")):
        assert all(t.endswith(p.state_code.lower()) for t in tenants(p))


def test_parish_guess_only_in_louisiana():
    assert not any("parish" in t for t in tenants(Place("x", "Ascension County", "TX", "county")))


def resp(status: int, body: object = None, ctype: str = "application/json") -> httpx.Response:
    text = json.dumps(body) if body is not None and ctype.startswith("application/json") else (body or "")
    return httpx.Response(status, text=text, headers={"content-type": ctype})


def test_a_real_tenant_reads_its_events_and_a_404_is_a_miss():
    text = vs.civicclerk_read(resp(200, EVENTS))
    assert text and "City Council" in text
    assert vs.civicclerk_read(resp(404, {"error": "not found"})) is None
    assert vs.civicclerk_read(resp(200, {"value": []})) == ""


def test_exact_guess_is_found():
    place = Place("tuscaloosa", "Tuscaloosa", "AL", "city", population=110000)
    index = name_index([place])
    result, why = vs.judge(place, Guess("tuscaloosaal", "exact"), vs.civicclerk_read(resp(200, EVENTS)) or "", index)
    assert result == "found", why


def test_shared_name_goes_to_the_place_with_a_population():
    city = Place("city", "Franklin", "WI", "city", population=36000)
    town = Place("town", "Franklin", "WI", "town")
    index = name_index([city, town])
    assert vs.judge(city, Guess("franklinwi", "exact"), "", index)[0] == "found"
    assert vs.judge(town, Guess("franklinwi", "exact"), "", index)[0] == "ambiguous"


def test_shortened_guess_needs_the_events_to_name_the_place():
    place = Place("agawam", "Agawam Town", "MA", "city")
    index = name_index([place])
    g = Guess("agawamma", "first_word")
    assert vs.judge(place, g, "City Council Meeting", index)[0] == "ambiguous"
    assert vs.judge(place, g, "Regular meeting of the Town of Agawam council", index)[0] == "found"


def test_a_school_boards_portal_is_not_the_county():
    county = Place("hanover", "Hanover County", "VA", "county", population=110000)
    index = name_index([county])
    result, why = vs.judge(county, Guess("hanovercova", "exact"), "School Board Regular Meeting", index)
    assert result == "ambiguous" and "school" in why


def run_sweep(
    tmp_path: Path, handler, places: list[Place], dry_run: bool = True, vendor: str = "civicclerk", resolver=None,
    order: list[str] | None = None, recordings: list[tuple[str, int]] = (), **options
) -> dict:
    class Cur:
        def __init__(self) -> None:
            self.rows: list = []

        def execute(self, sql: str, params=None) -> None:
            if "FROM public.jurisdictions" in sql:
                self.rows = [(p.jurisdiction_id, p.name, p.state_code, p.jurisdiction_type, p.geoid, p.population, p.website_url)
                             for p in places]
            elif "meeting_source_map" in sql:
                self.rows = list(recordings)
            else:
                self.rows = []

        def fetchall(self) -> list:
            return self.rows

        def __enter__(self):
            return self

        def __exit__(self, *exc) -> None:
            return None

    class Conn:
        def __init__(self) -> None:
            self.written: list[str] = []

        def cursor(self):
            return Cur()

        def commit(self) -> None:
            self.written.append("commit")
            if order is not None:
                order.append("commit")

        def rollback(self) -> None:
            return None

    args = argparse.Namespace(vendor=vendor, states=None, include_other_vendors=False, out_dir=str(tmp_path),
                              recheck=False, limit=0, gap=0.0, dry_run=dry_run, **options)

    conn = Conn()

    async def go() -> dict:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await vs.sweep(args, conn, client, resolver or vs.resolve)

    summary = asyncio.run(go())
    summary["written"] = conn.written
    return summary


def test_the_read_of_the_list_ends_before_the_first_request(tmp_path: Path):
    """A read left open for the hours a sweep takes blocks every rebuild of the tables it read."""
    order: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        order.append("request")
        return resp(404, {})

    run_sweep(tmp_path, handler, [Place("n", "Nowhere", "AL", "town")], order=order)
    assert order[0] == "commit" and order.count("commit") == 1 and "request" in order


def test_the_two_narrowing_options_reach_the_search(tmp_path: Path):
    places = [Place(j, n, "AL", "city", population=10) for j, n in (("a", "Alpha"), ("b", "Beta"), ("c", "Gamma"))]
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/robots.txt":
            asked.append(request.url.host.split(".")[0])
        return resp(404, {})

    run_sweep(tmp_path, handler, places, needs_agendas=True, recordings=[("b", 9), ("c", 2)])
    assert asked == ["betaal", "gammaal"]
    log = tmp_path / "civicclerk" / "checked.jsonl"
    log.write_text("".join(json.dumps({"jurisdiction_id": j, "result": r}) + "\n" for j, r in
                           (("a", "none"), ("b", "rejected"), ("c", "none"))))
    asked.clear()
    run_sweep(tmp_path, handler, places, recheck_rejected=True)
    assert asked == ["betaal"]


def test_sweep_finds_one_and_misses_the_other(tmp_path: Path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        if request.url.host.startswith("tuscaloosaal."):
            return resp(200, EVENTS)
        return resp(404, {"error": "not found"})

    places = [Place("t", "Tuscaloosa", "AL", "city", population=110000), Place("n", "Nowhere", "AL", "town")]
    summary = run_sweep(tmp_path, handler, places)
    assert summary["by_result"] == {"found": 1, "none": 1}
    assert summary["found"][0]["tenant"] == "tuscaloosaal"
    # A dry run writes nothing: no warehouse row, no checked list.
    assert summary["written"] == ["commit"]  # only the read of the list ending: nothing written
    assert not (tmp_path / "civicclerk" / "checked.jsonl").read_text()


def test_a_429_stops_the_sweep(tmp_path: Path):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        seen.append(request.url.host)
        return httpx.Response(429, text="slow down")

    places = [Place(str(i), f"Place {i}", "AL", "city", population=1000 - i) for i in range(5)]
    summary = run_sweep(tmp_path, handler, places)
    assert summary["by_result"] == {"blocked": 1}
    assert len(seen) == 1


def test_robots_that_disallow_us_stop_before_any_probe(tmp_path: Path):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        seen.append(str(request.url))
        return resp(404, {})

    summary = run_sweep(tmp_path, handler, [Place("t", "Tuscaloosa", "AL", "city")])
    assert summary["stopped"] == "robots" and seen == []


def test_places_on_this_vendor_are_skipped_and_other_vendors_go_last():
    a, b, c = Place("a", "Alpha", "TN", "city", population=10), Place("b", "Beta", "TN", "city", population=99), \
        Place("c", "Gamma", "TN", "city", population=50)
    platforms = {"b": {"legistar"}, "c": {"civicclerk"}}
    ids = lambda todo: [p.jurisdiction_id for p in todo]
    assert ids(vs.select_places([a, b, c], platforms, vs.CIVICCLERK)) == ["a"]
    assert ids(vs.select_places([a, b, c], platforms, vs.CIVICCLERK, include_other_vendors=True)) == ["a", "b"]
    assert vs.parse_states("al, ga") == ["AL", "GA"]


def test_needs_agendas_takes_only_places_with_recordings_most_first():
    places = [Place(i, i.title(), "TN", kind, population=n) for i, kind, n in
              (("big", "city", 900), ("busy", "town", 5), ("quiet", "city", 50), ("other", "city", 70))]
    platforms = {"other": {"legistar"}}
    recordings = {"busy": 40, "quiet": 2, "other": 9, "no_such_place": 7}
    ids = lambda **kw: [p.jurisdiction_id for p in vs.select_places(
        places, platforms, vs.CIVICCLERK, recordings=recordings, **kw)]
    assert ids() == ["busy", "quiet"]  # "big" has no recording; "other" is on another vendor
    assert ids(include_other_vendors=True) == ["busy", "other", "quiet"]
    assert vs.select_places(places, platforms, vs.CIVICCLERK, recordings={}) == []



# ------------------------------------------------------------------------------------------------------ eScribe

ORINDA = (FIXTURES / "escribe_orinda_ca.html").read_text()


def escribe_tenants(place: Place) -> list[str]:
    return [g.host for g in vs.escribe_guesses(place)]


def test_escribe_guesses_follow_known_tenant_names():
    assert escribe_tenants(Place("o", "Orinda", "CA", "city")) == ["pub-orinda", "pub-orindaca", "pub-cityoforinda"]
    assert "pub-alamance-nc" in escribe_tenants(Place("a", "Alamance County", "NC", "county"))
    assert escribe_tenants(Place("l", "Lane County", "OR", "county"))[0] == "pub-lanecounty"
    assert escribe_tenants(Place("t", "Lakewood", "NJ", "town"))[-1] == "pub-townoflakewood"


def page_judge(place: Place, tenant: str, html: str, others: list[Place] = ()) -> str:
    text = vs.escribe_read(httpx.Response(200, text=html)) or ""
    return vs.judge_page(place, vs.ESCRIBE, Guess(tenant, "exact"), text, name_index([place, *others]))[0]


def test_escribe_page_must_name_the_place_and_its_state():
    orinda = Place("o", "Orinda", "CA", "city", population=19000)
    assert page_judge(orinda, "pub-orinda", ORINDA) == "found"
    # A bare name is shared across states: Richmond, Virginia must not take a California page.
    assert page_judge(Place("r", "Richmond", "VA", "city"), "pub-orinda", ORINDA.replace("Orinda", "Richmond")) == "rejected"
    assert page_judge(Place("x", "Moraga", "CA", "city"), "pub-orinda", ORINDA) == "rejected"
    # The address carrying another state never matches, even when the page names the place.
    assert page_judge(orinda, "pub-orinda-nv", ORINDA) == "rejected"


def test_escribe_school_page_is_not_the_county():
    county = Place("g", "Gloucester County", "VA", "county", population=39000)
    html = "<h1>Gloucester County Public Schools</h1><p>Gloucester, Virginia</p>"
    assert page_judge(county, "pub-gloucesterva", html) == "rejected"


def test_escribe_sweep_skips_names_with_no_dns_record(tmp_path: Path):
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(f"{request.url.host}{request.url.path}")
        if request.url.path == "/robots.txt":
            return httpx.Response(404, text="")
        return httpx.Response(200, text=ORINDA, headers={"content-type": "text/html"})

    async def resolver(host: str) -> bool:
        return host == "pub-orinda.escribemeetings.com"

    places = [Place("o", "Orinda", "CA", "city", population=19000), Place("m", "Moraga", "CA", "town")]
    summary = run_sweep(tmp_path, handler, places, vendor="escribe", resolver=resolver)
    assert summary["by_result"] == {"found": 1, "none": 1}
    # Only the one name that resolved got web requests: its robots.txt and its page, once each.
    assert asked == ["pub-orinda.escribemeetings.com/robots.txt", "pub-orinda.escribemeetings.com/"]


def test_escribe_host_whose_robots_disallow_us_is_skipped(tmp_path: Path):
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        return httpx.Response(200, text="User-agent: *\nDisallow: /\n")

    async def resolver(host: str) -> bool:
        return True

    summary = run_sweep(tmp_path, handler, [Place("o", "Orinda", "CA", "city")], vendor="escribe", resolver=resolver)
    assert summary["by_result"] == {"none": 1}
    assert set(asked) == {"/robots.txt"}


# ----------------------------------------------------------------------------------------------------- Legistar

SEATTLE_LEGISTAR = (
    "<html><head><title>SEATTLE CITY COUNCIL - Welcome!</title>"
    "<style>.hidden{display:none}</style><script>var secret='Oregon';</script></head>"
    "<body><h1>Seattle City Council</h1><p>City of Seattle, WA 98104 &amp; Public Records</p></body></html>"
)


def legistar_tenants(place: Place) -> list[str]:
    return [g.host for g in vs.legistar_guesses(place)]


def test_legistar_guesses_follow_known_tenant_names():
    assert legistar_tenants(Place("s", "Seattle", "WA", "city")) == [
        "seattle", "seattlewa", "seattle-wa", "cityofseattle",
    ]
    assert legistar_tenants(Place("t", "Amherst", "MA", "town")) == [
        "amherst", "amherstma", "amherst-ma", "townofamherst",
    ]
    assert legistar_tenants(Place("k", "King County", "WA", "county")) == [
        "kingcounty", "king", "kingwa", "kingcountywa", "countyofking",
    ]
    assert all(g.kind == "exact" for g in vs.legistar_guesses(Place("k", "King County", "WA", "county")))
    assert vs.legistar_guesses(Place("x", "", "WA", "city")) == []
    assert vs.legistar_guesses(Place("x", "Seattle", "", "city")) == []


def test_legistar_read_handles_stub_html_and_errors():
    assert vs.legistar_read(httpx.Response(200, text="Invalid parameters!")) is None
    assert vs.legistar_read(httpx.Response(200, text="<html><title>Invalid parameters</title></html>")) is None
    assert vs.legistar_read(httpx.Response(200, text="   ")) is None
    assert vs.legistar_read(httpx.Response(404, text="Not Found")) is None
    assert vs.legistar_read(httpx.Response(302, headers={"location": "https://legistar.com/"})) is None
    text = vs.legistar_read(httpx.Response(200, text=SEATTLE_LEGISTAR))
    assert text is not None
    assert "SEATTLE CITY COUNCIL - Welcome!" in text
    assert "City of Seattle, WA 98104 & Public Records" in text
    assert "Oregon" not in text
    assert "display:none" not in text
    with pytest.raises(vs.VendorError, match="HTTP 500"):
        vs.legistar_read(httpx.Response(500, text="error"))


def legistar_page_judge(place: Place, tenant: str, html_body: str, others: list[Place] = ()) -> str:
    text = vs.legistar_read(httpx.Response(200, text=html_body)) or ""
    return vs.judge_page(place, vs.LEGISTAR, Guess(tenant, "exact"), text, name_index([place, *others]))[0]


def test_legistar_page_must_name_the_place_and_its_state():
    seattle = Place("s", "Seattle", "WA", "city", population=750000)
    assert legistar_page_judge(seattle, "seattle", SEATTLE_LEGISTAR) == "found"
    # A small place's bare name with no state in the page must be rejected (a large one: see best_known's test).
    small = Place("f", "Fairview", "TN", "city", population=9000)
    no_state = "<html><title>FAIRVIEW CITY COUNCIL - Welcome!</title><body>City of Fairview</body></html>"
    assert legistar_page_judge(small, "fairview", no_state) == "rejected"
    # Wrong state in page or host must be rejected.
    assert legistar_page_judge(Place("s2", "Seattle", "OR", "city"), "seattle", SEATTLE_LEGISTAR) == "rejected"
    assert legistar_page_judge(seattle, "seattle-or", SEATTLE_LEGISTAR) == "rejected"
    # Wrong place must be rejected.
    assert legistar_page_judge(Place("t", "Tacoma", "WA", "city"), "seattle", SEATTLE_LEGISTAR) == "rejected"
    # School board page must not match a county.
    county = Place("k", "King County", "WA", "county", population=2200000)
    school = "<title>King County Public Schools</title><p>Seattle, Washington</p>"
    assert legistar_page_judge(county, "kingcounty", school) == "rejected"


def test_legistar_sweep_uses_portal_host_and_tolerates_404_robots(tmp_path: Path):
    assert vs.VENDORS["legistar"] is vs.LEGISTAR
    assert vs.LEGISTAR.found_on == "legistar_sweep"
    assert vs.LEGISTAR.page_names_place is True
    assert vs.LEGISTAR.portal_url("seattle") == "https://seattle.legistar.com/"
    assert vs.build_parser().parse_args(["--vendor", "legistar"]).vendor == "legistar"

    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(f"{request.url.host}{request.url.path}")
        assert request.url.host != "webapi.legistar.com"
        if request.url.path == "/robots.txt":
            return httpx.Response(404, text="")
        if request.url.host == "seattle.legistar.com":
            return httpx.Response(200, text=SEATTLE_LEGISTAR, headers={"content-type": "text/html"})
        return httpx.Response(200, text="Invalid parameters!", headers={"content-type": "text/html"})

    places = [Place("s", "Seattle", "WA", "city", population=750000), Place("n", "Nowhere", "WA", "town")]
    summary = run_sweep(tmp_path, handler, places, vendor="legistar")
    assert summary["by_result"] == {"found": 1, "none": 1}
    assert summary["found"][0]["tenant"] == "seattle"
    assert asked[0] == "seattle.legistar.com/robots.txt"
    # Robots is read once at start, not per tenant; Seattle resolves on the first guess.
    assert asked.count("seattle.legistar.com/robots.txt") == 1
    assert sum(a.endswith("/robots.txt") for a in asked) == 1
    assert asked[1] == "seattle.legistar.com/"
    assert summary["written"] == ["commit"]  # only the read of the list ending: nothing written
    assert not (tmp_path / "legistar" / "checked.jsonl").read_text()


def test_legistar_robots_disallow_stops_before_any_probe(tmp_path: Path):
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        seen.append(str(request.url))
        return httpx.Response(200, text=SEATTLE_LEGISTAR, headers={"content-type": "text/html"})

    summary = run_sweep(tmp_path, handler, [Place("s", "Seattle", "WA", "city")], vendor="legistar")
    assert summary["stopped"] == "robots" and seen == []


# --------------------------------------------------------------------------------------------- PrimeGov / Granicus

CAMARILLO_PRIMEGOV = (
    "<html><head><title>City of Camarillo - Public Portal</title>"
    "<style>.hidden{display:none}</style><script>var secret='Oregon';</script></head>"
    "<body><h1>City of Camarillo</h1><p>Camarillo, CA 93010 &amp; Agendas</p>"
    "<a href='/public/portal/meetings'>Meetings</a></body></html>"
)

LOUDOUN_GRANICUS = (
    "<html><head><title>Loudoun County, VA - Meeting Archive</title>"
    "<style>.hidden{display:none}</style><script>var secret='Texas';</script></head>"
    "<body><h1>Loudoun County Board of Supervisors</h1><p>Leesburg, Virginia</p>"
    "<table><tr><td><a href='//loudoun.granicus.com/AgendaViewer.php?view_id=1&amp;clip_id=42'>Agenda</a></td></tr></table>"
    "</body></html>"
)

GRANICUS_ROBOTS = (
    "User-agent: *\n"
    "Disallow: /\n"
    "\n"
    "User-agent: Googlebot\n"
    "Allow: /\n"
    "Crawl-delay: 10\n"
)


def _req_resp(url: str, status: int, text: str, ctype: str = "text/html") -> httpx.Response:
    return httpx.Response(status, text=text, headers={"content-type": ctype}, request=httpx.Request("GET", url))


def test_respect_robots_disallow_only_false_for_primegov_and_granicus():
    assert {name for name, v in vs.VENDORS.items() if not v.respect_robots_disallow} == {"primegov", "granicus"}
    for name in ("civicclerk", "escribe", "legistar", "civicplus_agenda_center"):
        assert vs.VENDORS[name].respect_robots_disallow is True


def test_primegov_guesses_follow_expected_patterns():
    assert [g.host for g in vs.primegov_guesses(Place("c", "Camarillo", "CA", "city"))] == [
        "camarillo", "camarilloca", "camarillo-ca", "cityofcamarillo",
    ]
    assert [g.host for g in vs.primegov_guesses(Place("t", "Amherst", "MA", "town"))] == [
        "amherst", "amherstma", "amherst-ma", "townofamherst",
    ]
    assert [g.host for g in vs.primegov_guesses(Place("k", "Adams County", "WA", "county"))] == [
        "adamscounty", "adams", "adamswa", "adamscowa", "adamscountywa",
    ]
    assert all(g.kind == "exact" for g in vs.primegov_guesses(Place("c", "Camarillo", "CA", "city")))
    assert vs.primegov_guesses(Place("x", "", "CA", "city")) == []
    assert vs.primegov_guesses(Place("x", "Camarillo", "", "city")) == []


def test_primegov_read_handles_portal_redirects_logins_and_errors():
    text = vs.primegov_read(_req_resp("https://camarillo.primegov.com/public/portal", 200, CAMARILLO_PRIMEGOV))
    assert text is not None
    assert "City of Camarillo" in text
    assert "Camarillo, CA 93010 & Agendas" in text
    assert "Oregon" not in text
    assert "display:none" not in text

    assert vs.primegov_read(httpx.Response(404, text="Not Found")) is None
    assert vs.primegov_read(httpx.Response(302, headers={"location": "/account/login"})) is None
    assert vs.primegov_read(httpx.Response(200, text="   ")) is None
    assert vs.primegov_read(httpx.Response(200, text="<html><p>Page not found</p></html>")) is None
    assert vs.primegov_read(
        _req_resp("https://camarillo.primegov.com/account/login", 200, "<h1>City of Camarillo</h1><p>CA</p>")
    ) is None
    assert vs.primegov_read(
        httpx.Response(200, text='<form action="/account/login"><input type="password"></form><p>City of Camarillo, CA</p>')
    ) is None
    assert vs.primegov_read(
        httpx.Response(200, text='<form><input type="password"></form><p>Sign in</p>')
    ) is None
    with pytest.raises(vs.VendorError, match="HTTP 500"):
        vs.primegov_read(httpx.Response(500, text="server error"))


def test_primegov_sweep_ignores_disallow_honors_crawl_delay_and_dns_first(tmp_path: Path, monkeypatch):
    assert vs.VENDORS["primegov"] is vs.PRIMEGOV
    assert vs.PRIMEGOV.found_on == "primegov_sweep"
    assert vs.PRIMEGOV.dns_first is True
    assert vs.PRIMEGOV.robots_per_host is True
    assert vs.PRIMEGOV.page_names_place is True
    assert vs.PRIMEGOV.portal_url("camarillo") == "https://camarillo.primegov.com/public/portal"
    assert vs.build_parser().parse_args(["--vendor", "primegov"]).vendor == "primegov"

    asked: list[str] = []
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(vs.asyncio, "sleep", fake_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(f"{request.url.host}{request.url.path}")
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\nCrawl-delay: 5\n")
        return httpx.Response(200, text=CAMARILLO_PRIMEGOV, headers={"content-type": "text/html"})

    async def resolver(host: str) -> bool:
        return host == "camarillo.primegov.com"

    places = [Place("c", "Camarillo", "CA", "city", population=70000), Place("n", "Nowhere", "CA", "town")]
    summary = run_sweep(tmp_path, handler, places, vendor="primegov", resolver=resolver)
    assert summary["by_result"] == {"found": 1, "none": 1}
    assert summary["found"][0]["tenant"] == "camarillo"
    assert asked == ["camarillo.primegov.com/robots.txt", "camarillo.primegov.com/public/portal"]
    assert any(d > 4.0 for d in sleeps)


def test_primegov_403_and_429_stop_the_sweep(tmp_path: Path):
    async def resolver(host: str) -> bool:
        return True

    for status in (403, 429):
        seen: list[str] = []

        def handler(request: httpx.Request, code: int = status, log: list[str] = seen) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
            log.append(request.url.host)
            return httpx.Response(code, text="blocked")

        places = [Place(str(i), f"City {i}", "CA", "city", population=1000 - i) for i in range(4)]
        summary = run_sweep(tmp_path / str(status), handler, places, vendor="primegov", resolver=resolver)
        assert summary["by_result"] == {"blocked": 1}
        assert len(seen) == 1


def test_granicus_guesses_follow_expected_patterns():
    assert [g.host for g in vs.granicus_guesses(Place("a", "Atlanta", "GA", "city"))] == [
        "atlanta", "atlantaga", "atlanta-ga", "atlantacity", "cityofatlanta",
    ]
    assert [g.host for g in vs.granicus_guesses(Place("t", "Amherst", "MA", "town"))] == [
        "amherst", "amherstma", "amherst-ma", "amhersttown", "townofamherst",
    ]
    assert [g.host for g in vs.granicus_guesses(Place("l", "Loudoun County", "VA", "county"))] == [
        "loudouncounty", "loudoun", "loudounva", "loudouncountyva", "loudouncova",
    ]
    assert all(g.kind == "exact" for g in vs.granicus_guesses(Place("l", "Loudoun County", "VA", "county")))
    assert vs.granicus_guesses(Place("x", "", "VA", "county")) == []
    assert vs.granicus_guesses(Place("x", "Loudoun County", "", "county")) == []


def test_granicus_read_handles_archive_login_redirects_and_errors():
    text = vs.granicus_read(
        _req_resp("https://loudoun.granicus.com/ViewPublisher.php?view_id=1", 200, LOUDOUN_GRANICUS)
    )
    assert text is not None
    assert "Loudoun County, VA - Meeting Archive" in text
    assert "Leesburg, Virginia" in text
    assert "Texas" not in text
    assert "display:none" not in text

    # A real ViewPublisher page that also carries a login input in its chrome is still accepted.
    with_chrome_login = LOUDOUN_GRANICUS.replace("</body>", '<input type="password" name="pw"></body>')
    assert vs.granicus_read(
        _req_resp("https://loudoun.granicus.com/ViewPublisher.php?view_id=1", 200, with_chrome_login)
    ) is not None

    # Unknown tenant 404, login redirect, error stubs, and login forms return None.
    assert vs.granicus_read(httpx.Response(404, text="core/error/NotFound.aspx?Url=%2F")) is None
    assert vs.granicus_read(httpx.Response(302, headers={"location": "/account/login?ReturnUrl=%2F"})) is None
    assert vs.granicus_read(httpx.Response(200, text="   ")) is None
    assert vs.granicus_read(httpx.Response(200, text="<html><p>View not found</p></html>")) is None
    assert vs.granicus_read(
        _req_resp("https://bhamal.granicus.com/account/login?ReturnUrl=%2F", 200, "<h1>Birmingham, AL</h1>")
    ) is None
    assert vs.granicus_read(
        _req_resp("https://nope.granicus.com/core/error/NotFound.aspx", 200, "<h1>Not Found</h1>")
    ) is None
    assert vs.granicus_read(
        httpx.Response(200, text='<form action="/account/login"><input type="password"></form><p>Birmingham, AL</p>')
    ) is None
    assert vs.granicus_read(
        httpx.Response(200, text='<form><input type="password"></form><p>Sign in to Granicus</p>')
    ) is None
    with pytest.raises(vs.VendorError, match="HTTP 500"):
        vs.granicus_read(httpx.Response(500, text="server error"))


def test_granicus_check_robots_ignores_disallow_but_returns_crawl_delay():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://loudoun.granicus.com/robots.txt"
        return httpx.Response(200, text=GRANICUS_ROBOTS)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await vs.check_robots(client, vs.GRANICUS)

    assert asyncio.run(go()) == (True, 10.0)


def test_granicus_sweep_uses_view_publisher_ignores_disallow_and_honors_crawl_delay(tmp_path: Path, monkeypatch):
    assert vs.VENDORS["granicus"] is vs.GRANICUS
    assert vs.GRANICUS.found_on == "granicus_sweep"
    assert vs.GRANICUS.page_names_place is True
    assert vs.GRANICUS.dns_first is False
    assert vs.GRANICUS.portal_url("loudoun") == "https://loudoun.granicus.com/ViewPublisher.php?view_id=1"
    assert vs.build_parser().parse_args(["--vendor", "granicus"]).vendor == "granicus"

    asked: list[str] = []
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(vs.asyncio, "sleep", fake_sleep)

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(f"{request.url.host}{request.url.path}?{request.url.query.decode()}" if request.url.query
                     else f"{request.url.host}{request.url.path}")
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=GRANICUS_ROBOTS)
        if request.url.host == "loudoun.granicus.com":
            return httpx.Response(200, text=LOUDOUN_GRANICUS, headers={"content-type": "text/html"})
        if request.url.host == "bhamal.granicus.com":
            return httpx.Response(302, headers={"location": "/account/login?ReturnUrl=%2F"})
        return httpx.Response(404, text="NotFound.aspx")

    places = [
        Place("l", "Loudoun County", "VA", "county", population=430000),
        Place("n", "Nowhere", "VA", "town"),
    ]
    summary = run_sweep(tmp_path, handler, places, vendor="granicus")
    assert summary["by_result"] == {"found": 1, "none": 1}
    assert summary["found"][0]["tenant"] == "loudoun"
    # robots.txt checked once at start; first guess misses with 404, second guess hits ViewPublisher.php.
    assert asked[0] == "loudoun.granicus.com/robots.txt"
    assert sum("/robots.txt" in a for a in asked) == 1
    assert "loudoun.granicus.com/ViewPublisher.php?view_id=1" in asked
    # Crawl-delay: 10 from named search engine rule is honoured between requests.
    assert any(d > 9.0 for d in sleeps)


def test_granicus_403_and_429_stop_the_sweep(tmp_path: Path):
    for status in (403, 429):
        seen: list[str] = []

        def handler(request: httpx.Request, code: int = status, log: list[str] = seen) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
            log.append(request.url.host)
            return httpx.Response(code, text="blocked")

        places = [Place(str(i), f"County {i}", "VA", "county", population=1000 - i) for i in range(4)]
        summary = run_sweep(tmp_path / str(status), handler, places, vendor="granicus")
        assert summary["by_result"] == {"blocked": 1}
        assert len(seen) == 1


def test_robots_403_or_429_stops_before_any_probe(tmp_path: Path):
    for status in (403, 429):
        seen: list[str] = []

        def handler(request: httpx.Request, code: int = status, log: list[str] = seen) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(code, text="blocked")
            log.append(str(request.url))
            return httpx.Response(200, text=LOUDOUN_GRANICUS)

        summary = run_sweep(tmp_path / str(status), handler, [Place("l", "Loudoun County", "VA", "county")],
                            vendor="granicus")
        assert summary["stopped"] == "blocked" and seen == []




def _town(n: int) -> Place:
    return Place(f"p{n}", f"Town{n}", "AL", "city", population=1000 - n, website_url=f"https://www.town{n}.gov")


def test_one_towns_refusal_stops_only_that_town_on_its_own_site(tmp_path: Path):
    """CivicPlus is asked on each town's own site; on 2026-12-30 one 403 ended the search for the other 1,200."""
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403 if request.url.host == "www.town1.gov" else 404)

    summary = run_sweep(tmp_path, handler, [_town(1), _town(2), _town(3)], dry_run=False, vendor="civicplus_agenda_center")
    assert summary["by_result"] == {"blocked": 1, "none": 2}
    # The refusal is remembered, so the next run leaves that town alone.
    log = (tmp_path / "civicplus_agenda_center" / "checked.jsonl").read_text()
    assert {json.loads(line)["jurisdiction_id"] for line in log.splitlines()} == {"p1", "p2", "p3"}


def test_refusals_everywhere_stop_the_search(tmp_path: Path):
    summary = run_sweep(tmp_path, lambda request: httpx.Response(403), [_town(n) for n in range(30)], vendor="civicplus_agenda_center")
    assert summary["by_result"] == {"blocked": vs.MAX_ERRORS_IN_A_ROW}


def test_refusals_between_answers_stop_the_search_and_settle_nobody_refused(tmp_path: Path):
    """Every other site refusing us is a refusal everywhere too, and those towns are asked again another day."""
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(429 if int(re.search(r"\d+", request.url.host)[0]) % 2 else 404)

    summary = run_sweep(tmp_path, handler, [_town(n) for n in range(40)], dry_run=False, vendor="civicplus_agenda_center")
    assert summary["by_result"] == {"blocked": 10, "none": 10}
    rows = [json.loads(line) for line in (tmp_path / "civicplus_agenda_center" / "checked.jsonl").read_text().splitlines()]
    assert {row["result"] for row in rows} == {"none"}


def test_one_passing_failure_of_our_resolver_does_not_send_every_name_elsewhere(monkeypatch):
    ours, public = [], []

    class Loop:
        async def getaddrinfo(self, host, *a, **k):
            ours.append(host)
            raise vs.socket.gaierror(vs.socket.EAI_AGAIN, "try again")

    async def over_https(host):
        public.append(host)
        return False

    monkeypatch.setattr(vs, "_gave_up", vs.Counter())
    monkeypatch.setattr(vs, "resolve_over_https", over_https)
    monkeypatch.setattr(vs.asyncio, "get_running_loop", lambda: Loop())
    for n in range(5):
        coro = vs.resolve(f"town{n}.primegov.com")
        with pytest.raises(StopIteration) as done:
            coro.send(None)
        assert done.value.value is False
    # Each name that failed here was asked there; after three failures our own resolver is left alone.
    assert len(ours) == vs.GAVE_UP_TIMES and len(public) == 5


def test_the_public_resolver_is_told_who_we_are():
    seen = []

    async def go():
        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.headers["user-agent"])
            return httpx.Response(200, json={"Status": 3})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await vs.resolve_over_https("nowhere.primegov.com", client)

    asyncio.run(go())
    assert "open-navigator" in seen[0].lower()


@pytest.mark.parametrize(("body", "said"), [
    ({"Status": 3}, False), ({"Status": 0, "Answer": [{"data": "192.0.2.1"}]}, True), ({"Status": 0}, False), ({"Status": 2}, None),
])
def test_a_name_our_resolver_gives_up_on_is_asked_of_a_public_one(body, said):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, json=body))) as client:
            return await vs.resolve_over_https("nowhere.primegov.com", client)

    assert asyncio.run(go()) is said


SEATTLE, ERIE = Place("s", "Seattle", "WA", "city", population=750000), Place("e", "Erie", "PA", "city", population=94000)
ERIE_CO = Place("ec", "Erie", "CO", "town", population=30000)


def test_a_page_without_its_state_is_the_place_only_one_large_place_has_that_name():
    index = name_index([SEATTLE, ERIE, ERIE_CO])
    judged = lambda place, tenant, text: vs.judge_page(place, vs.VENDORS["legistar"], Guess(tenant, "exact"), text, index)[0]
    assert judged(SEATTLE, "seattle", "City of Seattle - Calendar") == "found"
    assert judged(ERIE, "erie", "City of Erie - Calendar") == "rejected"
    assert judged(SEATTLE, "seattle", "Calendar") == "rejected"  # Legistar's page does name its government


def test_primegovs_page_names_nobody_so_the_address_is_judged():
    index = name_index([SEATTLE, ERIE, ERIE_CO])
    judged = lambda place, tenant: vs.judge_page(
        place, vs.VENDORS["primegov"], Guess(tenant, "exact"), "Search - PrimeGov Portal", index)[0]
    assert (judged(SEATTLE, "seattle"), judged(ERIE, "eriepa"), judged(ERIE, "erie")) == ("found", "found", "rejected")


@pytest.mark.parametrize("page", [
    "County of Seattle - Board of Supervisors", "Seattle Unified School District", "City of Tacoma", "Tacoma County - Agendas",
])
def test_a_primegov_page_that_names_someone_else_is_not_the_places(page):
    index = name_index([SEATTLE, ERIE, ERIE_CO])
    assert vs.judge_page(SEATTLE, vs.PRIMEGOV, Guess("seattle", "exact"), page, index)[0] == "rejected"


def test_a_silent_page_that_fits_a_city_and_its_county_goes_to_a_person():
    city = Place("c", "San Diego", "CA", "city", population=1_400_000)
    county = Place("k", "San Diego County", "CA", "county", population=3_300_000)
    index = name_index([city, county])
    judged = lambda place, tenant: vs.judge_page(place, vs.PRIMEGOV, Guess(tenant, "exact"), "Search - PrimeGov Portal", index)[0]
    assert (judged(city, "sandiego"), judged(county, "sandiego")) == ("ambiguous", "ambiguous")
    assert judged(county, "sandiegocounty") == "found"
    dade = Place("d", "Miami-Dade County", "FL", "county", population=2_700_000)
    index = name_index([dade])
    assert judged(dade, "miamidade") == "found"  # no city has that name


def test_a_large_places_name_on_another_states_page_is_not_its_own():
    cambridge = Place("m", "Cambridge", "MA", "city", population=118_000)
    index = name_index([cambridge])
    judged = lambda page: vs.judge_page(cambridge, vs.VENDORS["escribe"], Guess("pub-cambridge", "exact"), page, index)[0]
    assert judged("City of Cambridge, Ontario - Council") == "rejected"
    assert judged("City of Cambridge, OH - Council") == "rejected"
    assert judged("City of Cambridge - Council") == "found"


def test_a_name_and_state_that_spell_another_place_prove_nothing():
    victor = Place("v", "Victor", "IA", "city", population=900)
    index = name_index([victor, Place("t", "Victoria", "TX", "city", population=65_000)])
    assert vs.judge_page(victor, vs.PRIMEGOV, Guess("victoria", "exact"), "Search - PrimeGov Portal", index)[0] == "rejected"


def test_only_the_portals_turned_down_are_asked_again(tmp_path: Path):
    path = tmp_path / "checked.jsonl"
    rows = [("a", "rejected"), ("b", "none"), ("c", "rejected"), ("c", "found")]
    path.write_text("".join(json.dumps({"jurisdiction_id": j, "result": r}) + "\n" for j, r in rows))
    assert vs.rejected_ids(path) == {"a"} and vs.rejected_ids(tmp_path / "none") == set()
