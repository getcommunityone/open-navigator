"""The routes that serve places, on the real public views (#5560): a private home is an area, never an address or its own point.

Runs the dbt SQL and each route's own query on a throwaway Postgres cluster made for this test. It never touches a configured
database. Every address and name here is made up.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import asyncpg
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages/ingestion/tests"))

import dbt_sql
from core_lib.privacy.home_area import load_homes
from test_home_address_tracts_5560 import (  # noqa: F401
    AREA,
    GROUP,
    HOMES,
    PLACES,
    POINT,
    PUBLIC_POINT,
    TRACT_POINT,
    build,
    cluster,
    db,
    url,
)

from api import privacy_redaction as pr
from api.home_places import fetch_places, without_area
from api.home_words import in_words
from api.routes import alerts, decisions, near_home, reel_map

pytestmark = pytest.mark.skipif(dbt_sql.BIN is None, reason="needs the Postgres server binaries for a throwaway cluster")

MIDDLE = TRACT_POINT  # the point inside the homes' tract
OLD_VIEWS = """
DROP VIEW public.event_place_geocoded CASCADE; DROP VIEW public.decision_place_label CASCADE;
CREATE VIEW public.event_place_geocoded AS SELECT * FROM gold.event_place_geocoded WHERE latitude IS NOT NULL;
CREATE VIEW public.decision_place_label AS SELECT * FROM gold.decision_place_label;
"""


@pytest.fixture
def address(url) -> str:  # noqa: F811
    """The same database as a URL, which asyncpg and SQLAlchemy take."""
    part = dict(p.split("=", 1) for p in url.split())
    return f"postgresql://{part['user']}@/{part['dbname']}?host={part['host']}"


@pytest.fixture
def served(db, monkeypatch):  # noqa: F811
    db.execute("""
        CREATE TABLE gold.event_meeting (event_meeting_id int, c1_event_id text, event_date text, meeting_date text);
        CREATE TABLE gold.event_meeting_jurisdiction (event_meeting_id int, geoid text);
    """)
    build(db)

    async def nobody() -> None:
        return None

    monkeypatch.setattr(pr, "ensure_officials", nobody)
    monkeypatch.setattr(near_home, "ensure_officials", nobody)
    return db


def _run(address: str, monkeypatch, module: Any, call: Any) -> Any:
    """``call()`` with ``module``'s pool on this database, its answer as JSON with the words the API writes."""

    async def go() -> Any:
        async with asyncpg.create_pool(address, min_size=1, max_size=2, server_settings={"search_path": "public,gold"}) as pool:

            async def get_pool() -> Any:
                return pool

            monkeypatch.setattr(module, "get_db_pool", get_pool)
            answer = await call()

            async def lookup(ids: set[str]) -> Any:
                async with pool.acquire() as conn:
                    return await load_homes(conn, ids)

            return (await in_words(answer.model_dump(mode="json"), lookup))[0]

    return asyncio.run(go())


def _hides_every_home(answer: Any) -> None:
    said = json.dumps(answer)
    for slug in HOMES:
        street = PLACES[slug][0]
        assert slug not in said and street not in said, slug
    assert str(POINT[0]) not in said and str(POINT[1]) not in said
    assert GROUP not in said and "block group" not in said.lower()


def test_the_map_puts_a_home_in_the_middle_of_its_area(served, address, monkeypatch) -> None:
    answer = _run(address, monkeypatch, decisions, lambda: decisions.get_decision_map(None, None, None, 100))
    _hides_every_home(answer)
    homes = [p for p in answer["pins"] if p["location_is_approximate"]]
    assert len(homes) == len(HOMES)  # no pin is lost
    assert {(p["latitude"], p["longitude"], p["normalized_address"], p["area_name"]) for p in homes} == {(*MIDDLE, None, AREA)}
    public = [p for p in answer["pins"] if not p["location_is_approximate"]]
    assert {p["place_id"] for p in public} == {"500_main_st", "city_hall"} and {p["area_name"] for p in public} == {None}
    assert {(p["latitude"], p["longitude"]) for p in public} == {PUBLIC_POINT}
    [hotel] = [p for p in public if p["place_id"] == "500_main_st"]
    assert hotel["normalized_address"].startswith("500 Main Street")


def test_a_home_near_the_reader_is_listed_without_a_distance(served, address, monkeypatch) -> None:
    async def around(lat: float, lon: float) -> near_home.NearHome:
        answer = near_home.NearHome(matched=True)
        await near_home._collect(answer, ["decision"], near_home.mile_sql, (lat, lon, *near_home.box(lat, lon, 1.0), 1.0))
        return answer

    near = _run(address, monkeypatch, near_home, lambda: around(*MIDDLE))
    _hides_every_home(near)
    assert near["counts"] == {"decision": len(HOMES)} and near["unavailable"] == []
    assert {(i["location_is_approximate"], i["distance_miles"]) for i in near["items"]} == {(True, None)}
    # at the home's own door the area's middle is miles away: nothing says a home is here
    assert _run(address, monkeypatch, near_home, lambda: around(*POINT))["counts"] == {"decision": 0}
    # a public place keeps its distance
    items = _run(address, monkeypatch, near_home, lambda: around(*PUBLIC_POINT))["items"]
    assert items and {(i["location_is_approximate"], i["distance_miles"]) for i in items} == {(False, 0.0)}


def test_an_alert_names_the_area_and_gives_no_distance_to_a_home(served, address) -> None:
    served.execute("CREATE TABLE staged (id int)")
    engine = create_engine(address.replace("postgresql://", "postgresql+psycopg2://"), connect_args={"options": "-c search_path=public,gold"})

    def scan() -> list[dict[str, Any]]:
        with Session(engine) as session:
            # the route stages the alert first; here that is one plain row
            session.add = lambda _alert: session.connection().exec_driver_sql("INSERT INTO staged VALUES (1)")
            session.refresh = lambda _alert: None
            asked = alerts.ProximityAlertCreate(alert_name="Test", target_radius_meters=50_000, latitude=MIDDLE[0], longitude=MIDDLE[1])
            return alerts.create_proximity_alert_and_scan(asked, alerts.User(user_id=1), session)["items"]

    items = scan()
    _hides_every_home(items)
    homes = [i for i in items if i["location_is_approximate"]]
    assert len(homes) == len(HOMES) and {(i["name"], i["distance"]) for i in homes} == {(f"An address in {AREA}", None)}
    public = [i for i in items if not i["location_is_approximate"]]
    assert any(i["name"].startswith("500 Main Street") for i in public) and all(i["distance"] > 0 for i in public)

    served.execute(OLD_VIEWS)
    old = scan()  # these views don't say which address is a home, so only a place with no number is given
    assert len(old) == 1 and not old[0]["location_is_approximate"] and not any(c.isdigit() for c in old[0]["name"])
    served.execute("SELECT count(*) FROM staged")
    assert served.fetchone() == (2,)  # the alert is kept when the first read fails
    engine.dispose()


async def _near(lat: float, lon: float) -> near_home.NearHome:
    answer = near_home.NearHome(matched=True)
    await near_home._collect(answer, ["decision"], near_home.mile_sql, (lat, lon, *near_home.box(lat, lon, 1.0), 1.0))
    return answer


def test_a_database_published_before_the_columns_gives_no_numbered_address(served, address, monkeypatch) -> None:
    served.execute(OLD_VIEWS)
    answer = _run(address, monkeypatch, decisions, lambda: decisions.get_decision_map(None, None, None, 100))
    assert {(p["place_id"], p["location_is_approximate"], p["area_name"]) for p in answer["pins"]} == {("city_hall", False, None)}
    assert _run(address, monkeypatch, near_home, lambda: _near(*POINT))["counts"] == {"decision": 0}
    near = _run(address, monkeypatch, near_home, lambda: _near(*PUBLIC_POINT))
    assert near["unavailable"] == [] and near["counts"]["decision"] > 0  # the ones about City Hall
    assert set(_labels(address)) == set()  # every label here is a numbered address


def test_a_public_place_comes_before_a_homes_area(served, address, monkeypatch) -> None:
    served.execute("UPDATE gold.event_place SET latitude = %s, longitude = %s WHERE place_id = 'city_hall'", MIDDLE)
    items = _run(address, monkeypatch, near_home, lambda: _near(*MIDDLE))["items"]
    assert items and {(i["location_is_approximate"], i["distance_miles"]) for i in items} == {(False, 0.0)}


def _labels(address: str) -> list[tuple[Any, ...]]:
    sql = "SELECT p.place_label, p.location_is_approximate AS location_is_approximate FROM decision_place_label p ORDER BY 1"

    async def go() -> list[tuple[Any, ...]]:
        conn = await asyncpg.connect(address, server_settings={"search_path": "public,gold"})
        try:
            return [tuple(r) for r in await fetch_places(conn, sql)]
        finally:
            await conn.close()

    return asyncio.run(go())


def test_the_reel_map_query_and_flag(served, address) -> None:
    assert set(_labels(address)) == {
        ("500 Main Street, Mobile, AL", False),
        (f"A home in {AREA}", True),
        (f"An address in {AREA}", True),
    }
    assert "p.location_is_approximate AS location_is_approximate" in reel_map._MEETING_SQL
    # a home's label still counts as one property, so the reel map leaves it out unless the headline is about a business
    row = {"place_label": f"A home in {AREA}", "headline": "Porch variance approved", "state_code": "AL", "jurisdiction_name": "Mobile",
           "decision_statement": "", "location_is_approximate": True, "latitude": 30.5, "longitude": -88.5, "town_latitude": 30.5,
           "town_longitude": -88.5, "town_area": 100.0}  # fmt: skip
    assert reel_map._place(row) is None
    shown = reel_map._place({**row, "headline": "New supermarket approved"})
    assert shown is not None and shown.location_is_approximate and (shown.latitude, shown.longitude) == (30.5, -88.5)


def test_the_reel_map_reads_places_through_the_fallback() -> None:
    old = without_area(reel_map._MEETING_SQL)
    assert "false AS location_is_approximate" in old
    assert "LEFT JOIN (SELECT * FROM decision_place_label WHERE concat_ws(' ', place_id, place_label) !~ '[0-9]') p ON" in old


def test_only_the_two_columns_change_for_an_older_database() -> None:
    assert without_area("SELECT g.location_is_approximate AS location_is_approximate, g.area_name AS area_name, g.latitude FROM t g") == (
        "SELECT false AS location_is_approximate, NULL::text AS area_name, g.latitude FROM t g"
    )
