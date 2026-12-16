"""#2754: free hosted community sites (GET /api/community-sites and /api/community-sites/{id}), with a fake pool.

Rows are shaped like public.jurisdictions / governing_body / body_membership / meeting_body; no database is touched.
The eligibility rule (owner, 2026-12-16): Census places and counties, or towns and townships that are governments,
with no website_url. Never school districts, special districts, states or statistical county subdivisions.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_api_governing_bodies import FakePool

import api.routes.community_sites as cs

PUBLISHED = datetime(2026, 12, 15, 6, 0, tzinfo=UTC)


def place(
    jid,
    name,
    category,
    jtype,
    is_gov,
    website=None,
    governing=None,
    governing_name=None,
    gov_site=None,
    funcstat=None,
):
    return {
        "jurisdiction_id": jid,
        "name": name,
        "display_name": name,
        "state_code": "VA",
        "state_name": "Virginia",
        "jurisdiction_type": jtype,
        "jurisdiction_category": category,
        "is_government": is_gov,
        "website_url": website,
        "governing_jurisdiction_id": governing,
        "governing_basis": "county" if governing else None,
        "funcstat": funcstat,
        "published_at": PUBLISHED,
        "governing_name": governing_name,
        "governing_state_code": "VA" if governing else None,
        "governing_state_name": "Virginia" if governing else None,
        "governing_website_url": gov_site,
    }


PLACES = {
    # A census-designated place governed by its county.
    "cdp_5100001": place(
        "cdp_5100001",
        "Lakeview",
        "municipality",
        "city",
        False,
        governing="county_51001",
        governing_name="Example County",
        gov_site="https://county.example.gov",
    ),
    # A CDP whose governing body we don't know.
    "cdp_0200002": place("cdp_0200002", "Northbay", "municipality", "city", False),
    # An incorporated town with no website.
    "town_5100003": place("town_5100003", "Smallton", "municipality", "city", True),
    # Ineligible: has a website, a school district, a statistical county subdivision.
    "city_5100004": place(
        "city_5100004",
        "Bigcity",
        "municipality",
        "city",
        True,
        website="https://bigcity.gov",
    ),
    "sd_5100005": place(
        "sd_5100005", "Example Schools", "school_district", "school_district", True
    ),
    "ccd_5100000006": place("ccd_5100000006", "North CCD", "township", "town", False),
    # #3911: a fictitious Census place (FUNCSTAT F) reads like a CDP but gets no site.
    "cdp_5100007": place("cdp_5100007", "Old Mill", "municipality", "city", False, funcstat="F"),
}
BOARD = {
    "governing_body_id": "g-board",
    "jurisdiction_id": "county_51001",
    "body_name": "Board of Supervisors",
    "body_type": "council",
    "is_primary": True,
    "meeting_count": 2,
    "first_meeting_date": date(2026, 1, 6),
    "last_meeting_date": date(2026, 11, 3),
}
MEMBER = {
    "body_membership_id": "m1",
    "governing_body_id": "g-board",
    "person_id": "p1",
    "member_name": "A. Supervisor",
    "role": "chair",
    "role_title": "Chair",
    "district": None,
    "start_date": None,
    "end_date": None,
    "is_current": True,
    "source": "officials",
}
MEETING = {
    "meeting_body_id": "mb1",
    "governing_body_id": "g-board",
    "body_name": "Board of Supervisors",
    "meeting_title": "Board of Supervisors - Nov 3, 2026",
    "meeting_date": date(2026, 11, 3),
    "video_url": None,
    "event_meeting_id": 42,
}


class Conn:
    def __init__(self, list_rows=None) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.list_rows = list_rows or []

    async def execute(self, sql, *args):
        return "OK"

    async def fetchrow(self, sql, *args):
        if "community_site_takedown" in sql:
            return None  # #3912: the hidden-page check is not one of the content queries counted here
        self.calls.append((sql, args))
        assert "FROM public.jurisdictions j" in sql
        return PLACES.get(args[0])

    async def fetch(self, sql, *args):
        self.calls.append((sql, args))
        if "count(*) OVER ()" in sql:
            return self.list_rows
        if "FROM public.meeting_body" in sql:
            return [MEETING] if args[0] == "county_51001" else []
        if "FROM public.governing_body" in sql:
            return [BOARD] if args[0] == "county_51001" else []
        if "FROM public.body_membership" in sql:
            return [MEMBER] if "g-board" in args[0] else []
        if "FROM public.body_recent_speaker" in sql:
            return []
        raise AssertionError(sql)


def _client(monkeypatch, conn):
    async def pool():
        return FakePool(conn)

    monkeypatch.setattr(cs, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cs.router, prefix="/api")
    return TestClient(app)


@pytest.mark.parametrize(
    ("category", "is_gov", "website", "expected"),
    [
        ("municipality", False, None, (True, None)),  # census-designated place
        ("municipality", True, None, (True, None)),  # incorporated place
        ("county", True, None, (True, None)),
        (
            "county",
            False,
            None,
            (True, None),
        ),  # a county with no government (Connecticut) is still a county
        ("township", True, None, (True, None)),  # town or township
        (
            "township",
            False,
            None,
            (False, "statistical_subdivision"),
        ),  # census county division
        ("school_district", True, None, (False, "not_a_census_place")),
        ("special_district", True, None, (False, "not_a_census_place")),
        ("state", True, None, (False, "not_a_census_place")),
        (None, False, None, (False, "not_a_census_place")),
        ("municipality", True, "https://x.gov", (False, "has_website")),
        ("municipality", True, "   ", (True, None)),  # a blank website is no website
    ],
)
def test_eligibility_rule(category, is_gov, website, expected):
    assert cs.eligibility(category, is_gov, website) == expected


def test_merged_city_county_county_is_not_eligible():
    # Davidson County points at Nashville's record (#2777), which holds the website.
    assert cs.eligibility("county", True, None, "consolidated_city") == (
        False,
        "consolidated_city",
    )
    assert cs.eligibility("municipality", False, None, "county") == (True, None)


@pytest.mark.parametrize(
    ("funcstat", "expected"),
    [
        ("I", (False, "inactive_census_place")),
        ("F", (False, "inactive_census_place")),
        ("f", (False, "inactive_census_place")),
        ("S", (True, None)),  # a census-designated place is still a community
        ("A", (True, None)),
        (None, (True, None)),  # no FUNCSTAT recorded: the rest of the rule decides
    ],
)
def test_inactive_or_fictitious_census_place_is_not_eligible(funcstat, expected):
    # #3911: FUNCSTAT I (inactive) and F (fictitious) places get no hosted site.
    assert cs.eligibility("municipality", False, None, None, funcstat) == expected


def test_sql_rule_matches_the_python_rule():
    where = " ".join(cs.ELIGIBLE_WHERE.split())
    assert "nullif(btrim(j.website_url), '') IS NULL" in where
    assert "j.governing_basis IS DISTINCT FROM 'consolidated_city'" in where
    assert "j.jurisdiction_category IN ('municipality', 'county')" in where
    assert "(j.jurisdiction_category = 'township' AND j.is_government)" in where
    assert "coalesce(j.funcstat, '') NOT IN ('I', 'F')" in where
    assert cs.INACTIVE_FUNCSTATS == {"I", "F"}
    assert (
        cs.PLACE_CATEGORIES == {"municipality", "county"}
        and cs.SUBDIVISION_CATEGORY == "township"
    )


def test_community_shows_its_governing_county(monkeypatch):
    conn = Conn()
    data = _client(monkeypatch, conn).get("/api/community-sites/cdp_5100001").json()
    assert (
        data["eligible"] is True
        and data["ineligible_reason"] is None
        and data["kind"] == "community"
    )
    assert data["governing"] == {
        "jurisdiction_id": "county_51001",
        "name": "Example County",
        "state_code": "VA",
        "state": "Virginia",
        "website_url": "https://county.example.gov",
        "governing_basis": "county",
    }
    assert [b["body_name"] for b in data["bodies"]] == ["Board of Supervisors"]
    assert data["bodies"][0]["members"][0]["member_name"] == "A. Supervisor"
    # Meetings are the county's, labelled with the county body's name, never the community's own.
    assert data["recent_meetings"][0]["body_name"] == "Board of Supervisors"
    queried = [
        args[0]
        for sql, args in conn.calls
        if "public.governing_body" in sql and "meeting_body" not in sql
    ]
    assert queried == ["county_51001"]
    assert data["sources"][0]["tables"] == ["public.jurisdictions"]
    assert data["sources"][0]["updated_at"].startswith("2026-12-15")


def test_community_with_unknown_governing_body_has_no_link_and_no_sections(monkeypatch):
    conn = Conn()
    data = _client(monkeypatch, conn).get("/api/community-sites/cdp_0200002").json()
    assert data["eligible"] is True and data["governing"] is None
    assert data["bodies"] == [] and data["recent_meetings"] == []
    assert len(conn.calls) == 1


def test_government_links_itself_and_empty_sections_stay_empty(monkeypatch):
    data = _client(monkeypatch, Conn()).get("/api/community-sites/town_5100003").json()
    assert data["kind"] == "government" and data["eligible"] is True
    assert (
        data["governing"]["jurisdiction_id"] == "town_5100003"
        and data["governing"]["website_url"] is None
    )
    assert data["bodies"] == [] and data["recent_meetings"] == []


@pytest.mark.parametrize(
    ("jid", "reason"),
    [
        ("city_5100004", "has_website"),
        ("sd_5100005", "not_a_census_place"),
        ("ccd_5100000006", "statistical_subdivision"),
        ("cdp_5100007", "inactive_census_place"),
    ],
)
def test_ineligible_place_answers_with_reason_and_no_sections(monkeypatch, jid, reason):
    conn = Conn()
    data = _client(monkeypatch, conn).get(f"/api/community-sites/{jid}").json()
    assert data["eligible"] is False and data["ineligible_reason"] == reason
    assert data["bodies"] == [] and data["recent_meetings"] == []
    assert len(conn.calls) == 1


def test_unknown_place_is_404(monkeypatch):
    assert (
        _client(monkeypatch, Conn()).get("/api/community-sites/nowhere").status_code
        == 404
    )


def test_list_uses_the_rule_and_filters_by_state(monkeypatch):
    rows = [
        {
            "jurisdiction_id": "cdp_5100001",
            "display_name": "Lakeview",
            "state_code": "VA",
            "state_name": "Virginia",
            "jurisdiction_type": "city",
            "is_government": False,
            "governing_jurisdiction_id": "county_51001",
            "governing_name": "Example County",
            "total": 1,
        }
    ]
    conn = Conn(list_rows=rows)
    data = (
        _client(monkeypatch, conn)
        .get("/api/community-sites", params={"state_code": "va"})
        .json()
    )
    assert data["total"] == 1 and data["state_code"] == "VA"
    assert (
        data["places"][0]["kind"] == "community"
        and data["places"][0]["governing_name"] == "Example County"
    )
    sql, args = conn.calls[0]
    assert cs.ELIGIBLE_WHERE in sql and args == ("VA", 50, 0)


def test_empty_list_is_zero_not_invented(monkeypatch):
    data = _client(monkeypatch, Conn()).get("/api/community-sites").json()
    assert data == {
        "state_code": None,
        "total": 0,
        "limit": 50,
        "offset": 0,
        "places": [],
    }
