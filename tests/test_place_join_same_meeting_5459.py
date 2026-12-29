"""A place slug repeats across meetings, so a decision's place is matched within its own meeting (#5459).

Each query's real join text runs on SQLite over two made-up meetings that both call a place "city_hall". No warehouse.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

from api.routes import decisions, near_home

ITEM_SIGNALS = Path(__file__).parents[1] / "dbt_project/models/intermediate/int_civic__item_signals.sql"


@pytest.fixture
def db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        CREATE TABLE event_decision (event_decision_id TEXT, analysis_id INT);
        CREATE TABLE event_decision_place (event_decision_id TEXT, place_id TEXT, is_primary BOOL);
        CREATE TABLE event_place_geocoded (place_id TEXT, analysis_id INT, latitude REAL, longitude REAL);
        CREATE VIEW decisions AS SELECT * FROM event_decision;
        INSERT INTO event_decision VALUES ('near', 1), ('far', 2);
        INSERT INTO event_decision_place VALUES ('near', 'city_hall', 1), ('far', 'city_hall', 1);
        INSERT INTO event_place_geocoded VALUES ('city_hall', 1, 10.0, -10.0), ('city_hall', 2, 50.0, -50.0);
        """
    )
    return con


RIGHT = [("far", 50.0), ("near", 10.0)]


def _between(sql: str, start: str, end: str) -> str:
    return sql[sql.index(start) : sql.index(end)]


def test_near_home_places_a_decision_at_its_own_meetings_place(db) -> None:
    joins = _between(near_home._MILE_ONLY["decision"], "FROM event_place_geocoded h", "LEFT JOIN event_meeting")
    assert sorted(db.execute(f"SELECT d.event_decision_id, h.latitude {joins}")) == RIGHT


def test_the_decision_map_pins_a_decision_at_its_own_meetings_place(db) -> None:
    joins = _between(decisions._MAP_SQL, "FROM event_decision d", "LEFT JOIN event_meeting")
    assert sorted(db.execute(f"SELECT d.event_decision_id, g.latitude {joins}")) == RIGHT


def test_item_signals_take_the_point_of_the_decisions_own_meeting(db) -> None:
    model = ITEM_SIGNALS.read_text()
    cte = re.search(r"decision_point as \((.*?)\n\),", model, re.DOTALL)[1]
    cte = re.sub(r"\{\{ ref\('(\w+)'\) \}\}", r"\1", cte)
    rows = db.execute(f"SELECT event_decision_id, primary_latitude FROM ({cte}) p")
    assert sorted(rows) == RIGHT
