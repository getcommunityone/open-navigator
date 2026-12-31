"""GET /api/lookup/school reads public_school (#5832). The database is a fake; the rows are made up for the test."""

from __future__ import annotations

import asyncio
import re
import string

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import school_lookup as route


def _row(n: int, name: str, state: str = "AL", city: str = "Testville", district: str | None = "test_sd_01") -> dict:
    return {
        "ncessch": str(n), "name": name, "school_type": "Regular School", "is_charter": False, "city": city, "state_code": state,
        "state": None, "run_by": "Test School District", "school_district_jurisdiction_id": district,
    }  # fmt: skip


class _Pool:
    def __init__(self, out):
        self.out, self.params = out, None

    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def fetch(self, _sql, *params):
        self.params = params
        if isinstance(self.out, Exception):
            raise self.out
        return self.out


def _get(monkeypatch, out, q, **params):
    pool = _Pool(out)

    async def fake():
        return pool

    monkeypatch.setattr(route, "get_db_pool", fake)
    app = FastAPI()
    app.include_router(route.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/lookup/school", params={"q": q, **params})

    return asyncio.run(go()), pool


def test_a_school_comes_with_the_district_that_runs_it(monkeypatch):
    body = _get(monkeypatch, [_row(1, "Buhl Elementary School"), _row(2, "Buhler Elementary")], '"Buhl Elementary"')[0].json()
    assert body["total"] == 1 and body["state_code"] is None
    (item,) = body["items"]
    assert item["name"] == "Buhl Elementary School"
    assert item["run_by"] == "Test School District" and item["school_district_jurisdiction_id"] == "test_sd_01"
    assert not {"principal", "phone", "address"} & set(item)


def test_a_school_with_no_district_page_has_no_link(monkeypatch):
    item = _get(monkeypatch, [_row(1, "Oak Academy", district=None)], "oak academy")[0].json()["items"][0]
    assert item["school_district_jurisdiction_id"] is None and item["run_by"] == "Test School District"


@pytest.mark.parametrize("q", [
    "elementary", "parks", "high school", "elementary school", "new high school", "public charter school", "community school",
    "school board", "charter school", "early learning center", "public preschool", "montessori", "high school football", "lincoln", "city charter", "zoning", "..", "junior high school", "elementary school, al",
])  # fmt: skip
def test_ordinary_words_name_no_school_and_ask_nothing(monkeypatch, q):
    r, pool = _get(monkeypatch, [_row(1, "Parks Elementary"), _row(2, "High School")], q)
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0 and pool.params is None


@pytest.mark.parametrize("typed,name", [
    ("buhl elementary", "Buhl Elementary School"),
    ("Buhl Elementary School", "BUHL ELEM."),
    ("buhl elementary", "BUHL EL SCH"),
    ("buhl el", "Buhl Elementary"),
    ("buhl school", "Buhl Elementary School"),
    ("buhl school", "Buhl Jr/Sr High School"),
    ("lincoln high", "LINCOLN H S"),
    ("lincoln elementary", "Lincoln Elementary - East"),
    ("st marys high school", "Saint Mary's High"),
    ("obrien middle", "O'Brien MS"),
    ("wa white elementary", "W. A. White Elem"),
    ("martin luther king elementary", "Martin Luther King Jr. Elementary"),
    ("lees summit west high", "LEE'S SUMMIT WEST HIGH"),
    ("Lee's Summit High School", "LEE'S SUMMIT SR. HIGH"),
    ("save high school", "S.A.V.E. High School"),
    ("S.A.V.E. High School", "Save High"),
    ("stem academy", "S T E M Academy"),
    ("F T Burns Middle School", "F T Burns Middle School"),
    ("ft burns middle", "F. T. Burns Middle School"),
    ("R.V. Traylor Elementary", "R.V.TRAYLOR ELEMENTARY"),
    ("eagle center high school", "E. A. G. L. E. Center High School - 07"),
    ("o me nok learning center", "'O Me-nok Learning Center"),
    ("ridgeline montessori", "Ridgeline Montessori"),
    ("hope charter", "Hope Charter School"),
    ("minneota secondary", "Minneota Secondary"),
    ("harding preschool", "Harding Preschool"),
    ("lincoln junior high", "LINCOLN JH"),
    ("st charles high", "ST.CHARLES SHS"),
    ("ps 12", "P.S. 12 James B Colgate"),
    ("P.S. 12 school", "P.S. 12 James B Colgate"),
    ("lincoln elementary east", "Lincoln Elementary East Campus"),
])  # fmt: skip
def test_the_same_name_written_another_way_matches(typed, name):
    assert route.names_a_school(typed) and route.matches(typed, name)
    # The first cut in SQL must let it through too.
    further, start, letter, after_a_mark = route.name_patterns(typed)
    low = name.lower()
    start = start.replace("[:punct:]", re.escape(string.punctuation)).replace("[:space:]", r"\s")
    assert re.search(start, low) and _like(further, low) and (_like(letter, low) or _like(after_a_mark, low))


def _like(pattern: str, text: str) -> bool:
    return re.fullmatch("".join({"%": ".*", "_": "."}.get(c, re.escape(c)) for c in pattern), text) is not None


@pytest.mark.parametrize("typed,name", [
    ("buhl elementary", "Buhler Elementary"),
    ("buhl elementary", "Buhl High School"),
    ("buhl elementary", "New Buhl Elementary"),
    ("park school", "Park View Elementary"),
    ("south elementary", "South El Monte High"),
    ("central school", "Central Park Elementary"),
    ("lincoln high", "Lincoln Junior/Senior High"),
    ("ps 12", "P.S. 120"),
])  # fmt: skip
def test_another_name_does_not_match(typed, name):
    assert not route.matches(typed, name)


def test_the_readers_town_then_state_come_first_and_the_total_counts_them_all(monkeypatch):
    rows = [
        _row(1, "Lincoln Elementary Annex", "AL", "Hometown"), _row(2, "Lincoln Elementary", "AK"),
        _row(3, "Lincoln Elem", "AL"), _row(4, "Lincoln Elementary School", "AL", "HOMETOWN"),
    ]  # fmt: skip
    body = _get(monkeypatch, rows, "lincoln elementary", near_state="al", near_city="Hometown", limit=3)[0].json()
    assert [i["ncessch"] for i in body["items"]] == ["4", "3", "2"]
    assert body["total"] == 4


def test_a_name_with_only_school_puts_the_readers_town_before_full_names_elsewhere(monkeypatch):
    rows = [
        _row(1, "Central School", "CT"), _row(2, "Central School", "AL"), _row(3, "Central High School", "AL", "Hometown"),
        _row(4, "Central Elementary School", "AL", "Hometown"), _row(5, "Central Middle School", "AL"),
    ]  # fmt: skip
    body = _get(monkeypatch, rows, "central school", near_state="AL", near_city="Hometown", limit=5)[0].json()
    assert [i["ncessch"] for i in body["items"]] == ["4", "3", "2", "5", "1"]
    # A kind was typed: the full name still comes first.
    body = _get(monkeypatch, rows[2:3] + [_row(6, "Central High", "CT"), _row(7, "Central High East", "AL", "Hometown")],
                "central high school", near_state="AL", near_city="Hometown")[0].json()  # fmt: skip
    assert [i["ncessch"] for i in body["items"]] == ["3", "6", "7"]


def test_the_state_filter_and_a_typed_state_hold_the_list(monkeypatch):
    r, pool = _get(monkeypatch, [], "buhl elementary", state="al")
    assert pool.params[0] == "AL" and r.json()["state_code"] == "AL"
    r, pool = _get(monkeypatch, [], "Buhl High School, Idaho")
    assert pool.params[0] == "ID" and r.json()["state_code"] == "ID"
    r, pool = _get(monkeypatch, [], "buhl high school idaho", state="AL")
    assert pool.params is None and r.json()["state_code"] == "AL"


@pytest.mark.parametrize("q", [
    "Lincoln Elementary in Alabama", "lincoln elementary, in al", "LINCOLN ELEMENTARY IN AL", "Lincoln Elementary Alabama",
])  # fmt: skip
def test_a_state_joined_with_in_is_not_part_of_the_name(monkeypatch, q):
    r, pool = _get(monkeypatch, [_row(1, "Lincoln Elementary School")], q)
    assert pool.params[0] == "AL" and r.json()["total"] == 1


def test_in_at_the_end_is_indiana(monkeypatch):
    r, pool = _get(monkeypatch, [_row(1, "Lincoln Elementary", "IN")], "lincoln elementary in")
    assert pool.params[0] == "IN" and r.json()["total"] == 1


def test_not_built_yet_says_so_and_a_failure_is_an_error(monkeypatch):
    r = _get(monkeypatch, asyncpg.exceptions.UndefinedTableError("x"), "buhl elementary")[0].json()
    assert r["available"] is False and r["items"] == []
    assert _get(monkeypatch, RuntimeError("x"), "buhl elementary")[0].status_code == 500
