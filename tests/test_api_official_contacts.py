"""GET /api/officials/contacts (#2360): a place's current local officials with an official phone or email."""
from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import official_contacts


class _Conn:
    def __init__(self, rows=None, missing=False, office=None, office_missing=False, members=None):
        self.rows = rows or []
        self.members = members or []
        self.member_calls: list[tuple[str, tuple[Any, ...]]] = []
        self.missing = missing
        self.office = office or []
        self.office_missing = office_missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.office_calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "jurisdiction_contact" in sql:  # city hall (#2481), recorded apart from the officials query
            self.office_calls.append((sql, params))
            if self.office_missing:
                raise asyncpg.exceptions.UndefinedTableError("missing")
            return self.office
        if "official\\_page:" in sql:  # council members with no contact (#5794), recorded apart too
            self.member_calls.append((sql, params))
            return self.members
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, params: dict, path: str = "/api/officials/contacts") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(official_contacts, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(official_contacts.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "id": "ocd-person/1", "full_name": "Pat Example", "title": "Mayor", "district": None,
        "phone": "205-555-0100", "email": None, "website_url": "https://example.gov", "email_source_url": None,
        "jurisdiction": "Tuscaloosa Government", "state_code": "AL",
    }
    base.update(kw)
    return base


def test_shapes_officials_and_passes_scope(monkeypatch) -> None:
    conn = _Conn(rows=[_row(), _row(id="ocd-person/2", full_name="Lee Sample", title="Council Member", district="3",
                                    phone=None, email="council3@example.gov")])
    r = _get(monkeypatch, conn, {"state": "al", "city": " Tuscaloosa ", "limit": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["state_code"] == "AL" and body["city"] == "Tuscaloosa" and body["available"] is True
    assert [o["name"] for o in body["officials"]] == ["Pat Example", "Lee Sample"]
    mayor, member = body["officials"]
    assert mayor == {
        "official_id": "ocd-person/1", "name": "Pat Example", "office": "Mayor", "level": "local", "district": None,
        "phone": "205-555-0100", "email": None, "contact_url": "https://example.gov", "source_url": None,
        "jurisdiction": "Tuscaloosa Government", "state_code": "AL",
    }
    assert member["email"] == "council3@example.gov" and member["phone"] is None and member["district"] == "3"
    sql, params = conn.calls[0]
    assert sql is official_contacts._SQL
    assert params == ("AL", ["tuscaloosa", "city of tuscaloosa", "town of tuscaloosa", "village of tuscaloosa"], 5)


def test_council_members_with_no_contact_are_named_apart(monkeypatch) -> None:
    """#5794: the council as the government's own page lists it, with nothing made up for a phone or email."""
    member = {"id": "official_page:1", "full_name": "Lee Sample", "title": "Council Member - Place 2", "website_url": "https://example.gov"}
    conn = _Conn(members=[member, {**member, "id": "official_page:2", "full_name": " "}])
    body = _get(monkeypatch, conn, {"state": "AL", "city": "Sampleton"}).json()
    assert body["officials"] == []
    assert body["members"] == [{"official_id": "official_page:1", "name": "Lee Sample", "office": "Council Member - Place 2",
                                "contact_url": "https://example.gov", "source_name": None}]
    [(sql, params)] = conn.member_calls
    assert params == ("AL", official_contacts.place_names("Sampleton"))
    assert "nullif(trim(phone), '') IS NULL" in sql and "nullif(trim(email), '') IS NULL" in sql and "is_current IS NOT FALSE" in sql

    county = _Conn(members=[member])
    r = _get(monkeypatch, county, {"state": "AL", "county": "Sample County"}, "/api/officials/county-contacts")
    assert [m["name"] for m in r.json()["members"]] == ["Lee Sample"]
    assert county.member_calls[0][1] == ("AL", "Sample")


def test_a_mayor_from_the_conference_of_mayors_is_named_with_the_source(monkeypatch) -> None:
    """#5934: those rows hold no phone or email, so the town page showed none of them."""
    mayor = {"id": "uscm:1", "full_name": "Pat Sample", "title": "Mayor", "website_url": None}
    winner = {"id": "uscm_election:1", "full_name": "Kim Sample", "title": "Mayor, elected November 2026", "website_url": None}
    assert [m["source_name"] for m in _get(monkeypatch, _Conn(members=[winner]), {"state": "NM", "city": "Sampleton"}).json()["members"]] == [
        "U.S. Conference of Mayors"]
    conn = _Conn(members=[mayor])
    body = _get(monkeypatch, conn, {"state": "NM", "city": "Sampleton"}).json()
    assert body["members"] == [{"official_id": "uscm:1", "name": "Pat Sample", "office": "Mayor", "contact_url": None,
                                "source_name": "U.S. Conference of Mayors"}]
    sql = conn.member_calls[0][0]
    assert "id LIKE 'uscm:%'" in sql and "id LIKE 'uscm\\_election:%'" in sql


def test_a_mayor_with_no_contact_is_named_whatever_the_source(monkeypatch) -> None:
    """#5943: New York's mayor was on record, without a phone or email, and the page didn't show one."""
    for official_id, source in (("ocd-membership/1", "Open States"), ("civicpatch:1", "CivicPatch"),
                                ("tml:1", "Texas Municipal League"), ("ocd-membership/scraped-1", None)):
        row = {"id": official_id, "full_name": "Pat Sample", "title": "Mayor", "website_url": None}
        conn = _Conn(members=[row])
        [member] = _get(monkeypatch, conn, {"state": "NY", "city": "Sampleton"}).json()["members"]
        assert (member["name"], member["source_name"]) == ("Pat Sample", source)
    assert "title ~* '^mayor(,.*)?$'" in conn.member_calls[0][0]


def test_the_mayor_is_listed_once(monkeypatch) -> None:
    other = {"id": "civicpatch:1", "full_name": "Patricia Example", "title": "Mayor", "website_url": None}
    seat = {"id": "official_page:1", "full_name": "Lee Sample", "title": "Council Member", "website_url": None}
    body = _get(monkeypatch, _Conn(rows=[_row()], members=[other, seat]), {"state": "AL", "city": "Tuscaloosa"}).json()
    assert [o["name"] for o in body["officials"]] == ["Pat Example"] and [m["name"] for m in body["members"]] == ["Lee Sample"]


def test_place_names_cover_census_names_and_saint() -> None:
    """The dbt macro city_match_key has the same cases in assert_city_match_key_names.sql."""
    for given, wanted in {
        "Nashville-Davidson metropolitan government (balance)": "nashville",
        "Louisville/Jefferson County metro government (balance)": "louisville",
        "Augusta-Richmond County consolidated government (balance)": "augusta",
        "Athens-Clarke County unified government (balance)": "athens",
        "Lexington-Fayette urban county": "lexington",
        "Indianapolis city (balance)": "indianapolis city",
        "Macon-Bibb County": "macon",
        "Anchorage municipality": "anchorage",
        "Urban Honolulu": "honolulu",
        "St. Paul": "saint paul",
        "St Paul": "saint paul",
        "Saint Paul": "saint paul",
        "City of Raleigh": "city of raleigh",
        "City of St. Louis": "city of saint louis",
        "Butte-Silver Bow (balance)": "butte",
    }.items():
        names = official_contacts.place_names(given)
        assert wanted in names and f"city of {wanted}" in names, given
    assert official_contacts.place_names("Winston-Salem") == ["winston-salem", "city of winston-salem", "town of winston-salem", "village of winston-salem"]
    assert "stockbridge" in official_contacts.place_names("Stockbridge") and "aint" not in "".join(official_contacts.place_names("Stockton"))


def test_sql_serves_only_current_local_officials_with_a_contact() -> None:
    sql = official_contacts._SQL
    assert "FROM contact_official" in sql
    assert "office IN ('government', 'executive')" in sql
    assert "is_current IS NOT FALSE" in sql
    assert "phone), '') IS NOT NULL OR nullif(trim(email)" in sql


def test_blank_fields_are_null_and_duplicate_names_collapse(monkeypatch) -> None:
    conn = _Conn(rows=[_row(phone="  ", email="mayor@example.gov", title=" "), _row(id="ocd-person/9", full_name="pat example")])
    officials = _get(monkeypatch, conn, {"state": "AL", "city": "Tuscaloosa"}).json()["officials"]
    assert len(officials) == 1
    assert officials[0]["phone"] is None and officials[0]["office"] is None


def test_missing_table_is_unavailable_not_an_error(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True), {"state": "AL", "city": "Tuscaloosa"})
    assert r.status_code == 200
    assert r.json() == {
        "state_code": "AL", "city": "Tuscaloosa", "available": False, "officials": [], "members": [], "office_contact": None,
    }


def test_bad_state_is_rejected(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {"state": "Alabama", "city": "Tuscaloosa"}).status_code == 400
    assert _get(monkeypatch, _Conn(), {"state": "AL"}).status_code == 422


def test_every_column_the_route_selects_is_in_the_public_projection() -> None:
    """#2429: the route reads public.contact_official, a PII-light projection with its own column list. A column the
    route selects but the projection leaves out answers 500 in every published database (the fake pool here can't see
    it), so check the route's SELECT against the projection in publish_public_serving.sql."""
    import re
    from pathlib import Path

    from models import odcs

    macro = (Path(__file__).resolve().parents[1] / "dbt_project/macros/publish_public_serving.sql").read_text(encoding="utf-8")
    served = set(odcs.projections(macro)["contact_official"]["columns"])
    selected = re.search(r"SELECT\s+(.*?)\s+FROM\s+contact_official", official_contacts._SQL, re.DOTALL | re.IGNORECASE)
    assert selected
    columns = {c.strip() for c in selected.group(1).split(",")}
    assert columns - served == set(), f"selected but not in the public projection: {sorted(columns - served)}"


def test_public_view_serves_current_officials_official_contacts_only() -> None:
    """#2363 (owner, 2026-12-07): the public contact_official view serves current officials' email and phone, from
    OpenStates, the government's own pages or the curated override, but never a former official's, and never a
    personal mailbox (free-mail domains). person_government stays redacted (the profile claim reads its hash)."""
    from pathlib import Path

    from models import odcs

    macro = (Path(__file__).resolve().parents[1] / "dbt_project/macros/publish_public_serving.sql").read_text(encoding="utf-8")
    proj = odcs.projections(macro)
    assert "email" not in proj["contact_official"]["redacted"]
    assert "phone" not in proj["contact_official"]["redacted"]
    assert {"email", "phone"} <= set(proj["person_government"]["redacted"])
    import re

    sql = re.search(r"'contact_official':\s*\n\s*'select .*?from gold\.contact_official'", macro, re.DOTALL).group(0)
    assert "is_current is not false" in sql
    for domain in ("gmail", "yahoo", "hotmail", "aol", "outlook", "icloud"):
        assert domain in sql, domain


def _county_row(**kw) -> dict[str, Any]:
    return _row(id="civicpatch:anderson-tx-county-commissioner-chapin", full_name="Jane Chapin",
                title="County Commissioner", district="Precinct 1", phone="903-555-0100",
                website_url="http://www.co.anderson.tx.us/", jurisdiction="County of Anderson", state_code="TX", **kw)


def test_county_contacts_match_by_name_with_or_without_the_word_county(monkeypatch) -> None:
    conn = _Conn(rows=[_county_row()])
    r = _get(monkeypatch, conn, {"state": "tx", "county": "Anderson County"}, "/api/officials/county-contacts")
    assert r.status_code == 200
    body = r.json()
    assert body["state_code"] == "TX" and body["county"] == "Anderson County" and body["available"] is True
    assert body["officials"][0]["name"] == "Jane Chapin" and body["officials"][0]["district"] == "Precinct 1"
    assert body["officials"][0]["jurisdiction"] == "County of Anderson"
    sql, params = conn.calls[0]
    assert sql is official_contacts._COUNTY_SQL
    assert params == ("TX", "Anderson", 10)  # "County" stripped before matching
    _get(monkeypatch, conn, {"state": "TX", "county": "anderson"}, "/api/officials/county-contacts")
    assert conn.calls[1][1] == ("TX", "anderson", 10)


def test_county_sql_serves_only_current_county_officers_with_a_contact_and_is_projected() -> None:
    import re
    from pathlib import Path

    from models import odcs

    sql = official_contacts._COUNTY_SQL
    assert "office = 'county'" in sql and "is_current IS NOT FALSE" in sql
    assert "phone), '') IS NOT NULL OR nullif(trim(email)" in sql
    macro = (Path(__file__).resolve().parents[1] / "dbt_project/macros/publish_public_serving.sql").read_text(encoding="utf-8")
    served = set(odcs.projections(macro)["contact_official"]["columns"])
    selected = re.search(r"SELECT\s+(.*?)\s+FROM\s+contact_official", sql, re.DOTALL | re.IGNORECASE)
    assert {c.strip() for c in selected.group(1).split(",")} - served == set()


def test_county_contacts_unavailable_and_bad_input(monkeypatch) -> None:
    path = "/api/officials/county-contacts"
    r = _get(monkeypatch, _Conn(missing=True), {"state": "TX", "county": "Anderson"}, path)
    assert r.json() == {"state_code": "TX", "county": "Anderson", "available": False, "officials": [], "members": []}
    assert _get(monkeypatch, _Conn(), {"state": "Texas", "county": "Anderson"}, path).status_code == 400
    assert _get(monkeypatch, _Conn(), {"state": "TX"}, path).status_code == 422


def test_county_key_strips_only_a_trailing_county_or_parish():
    from api.routes.official_contacts import _county_key

    assert _county_key("Anderson County") == "Anderson"
    assert _county_key("  St.  Tammany   Parish ") == "St. Tammany"
    assert _county_key("County") == "County"
    assert _county_key("Anderson") == "Anderson"
    assert _county_key("x" + " " * 5000 + "y county") == "x y"


# --- City hall's phone and email beside the officials (#2481) ---


def _office(**kw) -> dict[str, Any]:
    # A test fixture, not real data.
    base = {"phone": "205-555-0199", "email": "cityhall@example.gov", "source_url": "https://league.example/al"}
    base.update(kw)
    return base


def test_office_contact_is_served_beside_the_officials(monkeypatch) -> None:
    conn = _Conn(rows=[], office=[_office()])
    body = _get(monkeypatch, conn, {"state": "al", "city": " Tuscaloosa "}).json()
    assert body["officials"] == []
    assert body["office_contact"] == {
        "phone": "205-555-0199", "email": "cityhall@example.gov", "source_url": "https://league.example/al",
    }
    sql, params = conn.office_calls[0]
    assert sql is official_contacts._OFFICE_SQL and params == ("AL", "Tuscaloosa")


def test_office_contact_is_null_when_missing_ambiguous_blank_or_unpublished(monkeypatch) -> None:
    q = {"state": "AL", "city": "Tuscaloosa"}
    assert _get(monkeypatch, _Conn(rows=[_row()]), q).json()["office_contact"] is None  # no row
    two = _Conn(office=[_office(), _office(phone="205-555-0111")])
    assert _get(monkeypatch, two, q).json()["office_contact"] is None  # a city and a town of one name
    blank = _Conn(office=[_office(phone=" ", email=None)])
    assert _get(monkeypatch, blank, q).json()["office_contact"] is None
    r = _get(monkeypatch, _Conn(rows=[_row()], office_missing=True), q)
    assert r.status_code == 200 and r.json()["office_contact"] is None
    assert r.json()["officials"][0]["name"] == "Pat Example"  # the officials still come back


def test_office_contact_survives_an_unpublished_officials_table(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(missing=True, office=[_office(email=None)]), {"state": "AL", "city": "Tuscaloosa"}).json()
    assert body["available"] is False and body["officials"] == []
    assert body["office_contact"]["phone"] == "205-555-0199" and body["office_contact"]["email"] is None


def test_office_sql_matches_the_place_and_needs_a_contact() -> None:
    sql = official_contacts._OFFICE_SQL
    assert "FROM jurisdiction_contact" in sql and "JOIN jurisdictions" in sql
    assert "j.state_code = $1" in sql and "LIMIT 2" in sql
    assert "phone), '') IS NOT NULL OR nullif(trim(jc.email)" in sql
