"""The routes' real city-scope SQL, run on Postgres against stored name forms (#1662; the fixes were #946, #1171).

The seed stores one city three ways ("Tuscaloosa", "City of Tuscaloosa", "Tuscaloosa city"), beside its county and its
school district. A city scope must count the three and neither of the others. All rows are synthetic (seed.sql).
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import pytest

from api.routes import data_centers, topic_caption_facts, topic_companies, topic_timeline, topics

pytestmark = pytest.mark.db


def query(dsn: str, sql: str, *params: Any) -> list[dict]:
    async def go() -> list[dict]:
        conn = await asyncpg.connect(dsn)
        try:
            return [dict(r) for r in await conn.fetch(sql, *params)]
        finally:
            await conn.close()

    return asyncio.run(go())


def test_seed_holds_the_awkward_forms(seeded_db):
    """The old substring match counted nine meetings for the city: the bug the seed must be able to show."""
    rows = query(
        seeded_db,
        "select count(distinct video_id)::int as n from data_center_meeting_mention "
        "where state_code = $1 and jurisdiction_name ilike $2",
        "AL", "%Tuscaloosa%",
    )
    assert rows[0]["n"] == 9


@pytest.mark.parametrize("city", ["Tuscaloosa", "tuscaloosa", "City of Tuscaloosa", " Tuscaloosa  city "])
def test_data_center_city_count_takes_every_form_of_the_city(seeded_db, city):
    rows = query(seeded_db, topic_caption_facts.DC_CITY_SQL, "AL", topics._city_param(city))
    assert rows[0]["n"] == 4  # not the county's 3 nor the school district's 2, and not Georgia's Tuscaloosa


def test_place_match_keeps_a_county_its_own_scope(seeded_db):
    for city, expected in (("Tuscaloosa", 4), ("Tuscaloosa County", 3), ("Tuscaloosa City School District", 2)):
        params: list[Any] = ["AL"]
        where = data_centers.place_match("m.jurisdiction_name", city, params)
        rows = query(
            seeded_db,
            f"select count(distinct m.video_id)::int as n from data_center_meeting_mention m "
            f"where m.state_code = $1 and {where}",
            *params,
        )
        assert rows[0]["n"] == expected, city


def test_place_match_on_two_columns(seeded_db):
    params: list[Any] = []
    where = data_centers.place_match(("l.city", "l.jurisdiction_name"), "Tuscaloosa", params)
    rows = query(seeded_db, f"select count(*)::int as n from topic_transcript_link l where l.topic_id = 100001 and {where}", *params)
    assert rows[0]["n"] == 3


def test_topic_meetings_count(seeded_db):
    city = topics._city_param("Tuscaloosa")
    assert query(seeded_db, topics._TOPIC_MEETINGS_COUNT_SQL, 100001, "AL", city)[0]["count"] == 3
    assert query(seeded_db, topics._TOPIC_MEETINGS_COUNT_SQL, 100001, "AL", None)[0]["count"] == 6
    assert query(seeded_db, topics._TOPIC_MEETINGS_COUNT_SQL, 100001, "GA", city)[0]["count"] == 0


def test_topic_companies_in_a_city(seeded_db):
    sql, params = topic_companies.build_companies_query("syn-topic", "AL", "Tuscaloosa")
    by_key = {r["company_key"]: r for r in query(seeded_db, sql, *params)}
    assert (by_key["syn-co-a"]["meetings"], by_key["syn-co-a"]["decisions"]) == (2, 0)  # the county's decision is out
    assert by_key["syn-co-a"]["jurisdiction_name"] == "City of Tuscaloosa"  # newest mention in scope
    assert (by_key["syn-co-b"]["meetings"], by_key["syn-co-b"]["decisions"]) == (0, 0)  # named only at the county
    assert by_key["syn-co-b"]["title"] is None


def test_topic_companies_state_scope_counts_everything(seeded_db):
    sql, params = topic_companies.build_companies_query("syn-topic", "AL", None)
    by_key = {r["company_key"]: r for r in query(seeded_db, sql, *params)}
    assert (by_key["syn-co-a"]["meetings"], by_key["syn-co-a"]["decisions"]) == (2, 1)
    assert by_key["syn-co-b"]["meetings"] == 1


def canonical(dsn: str, state: str, city: str) -> str | None:
    async def go() -> str | None:
        conn = await asyncpg.connect(dsn)
        try:
            return (await topic_timeline.resolve_canonical_city(conn, topic_timeline.build_scope(state, city))).city
        finally:
            await conn.close()

    return asyncio.run(go())


@pytest.mark.parametrize("city", ["tuscaloosa", "TUSCALOOSA", "City of Tuscaloosa", " Tuscaloosa  city "])
def test_scope_city_is_the_canonical_name(seeded_db, city):
    """#1354: any form of the name answers the government's stored name, not the county that shares its prefix."""
    assert canonical(seeded_db, "AL", city) == "Tuscaloosa"


def test_scope_city_for_a_county_or_district_stays_its_own(seeded_db):
    assert canonical(seeded_db, "AL", "tuscaloosa county") == "Tuscaloosa County"
    assert canonical(seeded_db, "AL", "tuscaloosa city school district") == "Tuscaloosa City School District"


def test_scope_city_with_no_government_is_echoed(seeded_db):
    assert canonical(seeded_db, "AL", "tusc") == "tusc"  # no prefix guessing
    assert canonical(seeded_db, "AL", "Atlantis") == "Atlantis"
    assert canonical(seeded_db, "GA", "tuscaloosa") == "Tuscaloosa"  # the state limits the lookup
