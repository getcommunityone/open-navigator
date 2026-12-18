"""The vendor portal sweep (#4448): guesses, judging and the stop rules, with saved answers and no network."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import httpx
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
    tmp_path: Path, handler, places: list[Place], dry_run: bool = True, vendor: str = "civicclerk", resolver=None
) -> dict:
    class Cur:
        def __init__(self) -> None:
            self.rows: list = []

        def execute(self, sql: str, params=None) -> None:
            if "FROM public.jurisdictions" in sql:
                self.rows = [(p.jurisdiction_id, p.name, p.state_code, p.jurisdiction_type, p.geoid, p.population)
                             for p in places]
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

        def rollback(self) -> None:
            return None

    args = argparse.Namespace(vendor=vendor, states=None, include_other_vendors=False, out_dir=str(tmp_path),
                              recheck=False, limit=0, gap=0.0, dry_run=dry_run)

    conn = Conn()

    async def go() -> dict:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await vs.sweep(args, conn, client, resolver or vs.resolve)

    summary = asyncio.run(go())
    summary["written"] = conn.written
    return summary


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
    assert summary["written"] == []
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
