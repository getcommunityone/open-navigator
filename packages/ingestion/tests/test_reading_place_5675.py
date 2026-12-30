"""A lighter reading's place keeps its words, and a place stored blank gets them back (#5675).

Runs the real dbt SQL on a throwaway Postgres cluster made for this test (dbt_sql.py); it never touches a configured
database. Every address and name here is made up.
"""

import json

import dbt_sql
import psycopg2
import pytest

pytestmark = pytest.mark.skipif(
    dbt_sql.BIN is None,
    reason="needs the Postgres server binaries for a throwaway cluster",
)

SETUP = """
CREATE SCHEMA bronze; CREATE SCHEMA gold; CREATE SCHEMA civic_core;
CREATE TABLE bronze.bronze_events_analysis_ai (id int, event_id int, structured_analysis jsonb, ai_model text, created_at timestamp);
CREATE TABLE gold.bronze_places_from_ai (source_event_id_place_id text, source_event_id int, source_ai_model text, place_id text,
  raw_text text, normalized_address text, place_type text, street_address text, city text, state_code text, geocode_query text,
  latitude float8, longitude float8, geocode_status text, linked_decision_ids jsonb, linked_item_ids jsonb, mention_count int,
  extracted_at timestamp);
CREATE TABLE gold.int_event_meeting_key (analysis_source_id int, event_meeting_id int);
CREATE TABLE civic_core.civic_event (legacy_id int, id text, state text, jurisdiction_name text, jurisdiction_type text, city text);
INSERT INTO civic_core.civic_event VALUES (10,'e10','AL','Exampleville','municipality',null), (20,'e20','AL','Sample County','county',null);
"""
BRONZE, MART = "gold.bronze_places_from_ai", "gold.event_place"
T1, T2 = "2026-12-01 10:00", "2026-12-08 10:00"
FULL = {
    "place_id": "P1",
    "raw_text": "12 Oak Street",
    "normalized_address": "12 Oak St, Otherton, AL",
    "place_type": "named_site",
    "street_address": "12 Oak St",
    "city": "Otherton",
    "state": "AL",
    "geocode_query": "12 Oak St, Otherton, AL",
}


@pytest.fixture(scope="module")
def cluster():
    with dbt_sql.server() as url:
        yield url


@pytest.fixture
def dbt(cluster):
    conn = psycopg2.connect(dbt_sql.new_database(cluster))
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SETUP)
    db = dbt_sql.DbtSql(cur)
    view = db.render(db.models["int_event_place__reading"].read_text())
    cur.execute(f"CREATE VIEW gold.int_event_place__reading AS {view}")
    yield db
    conn.close()


def read(dbt, reading, event, places, at=T1):
    """A reading of one meeting, with its places."""
    dbt.cur.execute(
        "INSERT INTO bronze.bronze_events_analysis_ai VALUES (%s, %s, %s, 'm', %s)",
        (reading, event, json.dumps({"places": places}), at),
    )
    dbt.cur.execute(
        "INSERT INTO gold.int_event_meeting_key VALUES (%s, %s)", (reading, event * 100)
    )


def load(dbt):
    """bronze_places_from_ai's own SELECT, on every reading."""
    sql = dbt.render(dbt.models["bronze_places_from_ai"].read_text(), this=BRONZE)
    columns = "source_event_id_place_id, source_event_id, source_ai_model, place_id, raw_text, normalized_address, place_type, street_address, city, state_code, geocode_query, extracted_at"
    dbt.cur.execute(f"INSERT INTO {BRONZE} ({columns}) SELECT {columns} FROM ({sql}) s")


def one(dbt, place, event=10):
    """The place as event_place gets it from a reading that gives only this."""
    read(dbt, 1, event, [{"place_id": "P1", **place}])
    load(dbt)
    return dbt.query(
        "SELECT raw_text, place_type, street_address, place_city, geocode_query FROM gold.int_event_place__reading"
    ).rows[0]


@pytest.mark.parametrize(
    "name", ["raw_text", "place_raw", "raw", "raw_name", "name_raw", "raw_mention", "address_raw", "address", "name", "label",
             "site_name", "site_name_raw", "site"]
)  # fmt: skip
def test_every_name_a_reading_gives_the_words_is_read(dbt, name):
    assert one(dbt, {name: " 12 Oak Street "}) == (
        "12 Oak Street", "street_address", "12 Oak Street", "Exampleville", "12 Oak Street, Exampleville, AL")  # fmt: skip


@pytest.mark.parametrize(
    ("place", "kind"),
    [
        ({"raw": "12 Oak Street", "type": "address"}, "street_address"),
        ({"raw": "1200-B N. Oak Street", "kind": "property"}, "street_address"),
        ({"raw": "the old mill", "type": "Named Site"}, "facility"),
        ({"raw": "Oak School", "place_kind": "school-site"}, "school"),
        ({"raw": "Oak Road", "kind": "county_road"}, "street"),
        ({"raw": "Old Town", "type": "historic district"}, "neighborhood"),
        ({"raw": "12 Oak Diner", "type": "business"}, "facility"),
        ({"raw": "9th Avenue", "type": "street"}, "street"),
        # Nothing says what these are, and we don't guess.
        ({"raw": "9th Avenue"}, None),
        ({"raw": "12 acres by the river"}, None),
        ({"raw": "Oak Road"}, None),
    ],
)
def test_the_kind_is_the_readings_own_word_or_a_house_number(dbt, place, kind):
    assert one(dbt, place)[1] == kind


@pytest.mark.parametrize(
    ("words", "city"),
    [
        ("12 Oak Street", "Exampleville"),
        ("12 Oak Street, Otherton", "Otherton"),
        ("12 Oak Street, Otherton, AL 35000", "Otherton"),
        ("12 Oak Street, Northeast, Otherton, Alabama", "Otherton"),
        ("12 Oak Street, Otherton Alabama", "Otherton"),
        ("12 Oak Street, Suite B", "Exampleville"),
        ("12 Oak Street, Block 4 Lot 12", "Exampleville"),
    ],
)
def test_an_address_is_in_the_city_it_names_or_its_meetings(dbt, words, city):
    assert one(dbt, {"raw": words})[2:] == (
        "12 Oak Street", city, f"12 Oak Street, {city}, AL")  # fmt: skip


def test_a_county_meetings_place_gets_no_made_up_city(dbt):
    assert one(dbt, {"raw": "12 Oak Street"}, event=20)[3:] == (
        None, "12 Oak Street, Sample County, AL")  # fmt: skip


def test_a_full_reading_is_kept_as_it_is(dbt):
    assert one(dbt, FULL) == (
        "12 Oak Street", "named_site", "12 Oak St", "Otherton", "12 Oak St, Otherton, AL")  # fmt: skip
    # Not even an address the reading itself left out is worked out for it.
    read(dbt, 2, 20, [{**FULL, "street_address": None, "city": None}])
    load(dbt)
    assert dbt.query(
        "SELECT street_address, place_city, place_type FROM gold.int_event_place__reading WHERE analysis_id = 2000"
    ).rows == [(None, None, "named_site")]


def test_a_blank_place_gets_its_words_back_and_nothing_else_changes(dbt):
    read(
        dbt,
        1,
        10,
        [{"place_id": "P1", "raw": "12 Oak Street"}, {**FULL, "place_id": "P2"}],
    )
    # The same id on another reading: a place is only filled from the reading it came from.
    dbt.cur.execute(
        f"INSERT INTO {BRONZE} (source_event_id_place_id, source_event_id, place_id, normalized_address, extracted_at) VALUES "
        "('1_P1', 1, 'P1', NULL, %s), ('1_P2', 1, 'P2', 'as stored', %s), ('9_P1', 1, 'P1', NULL, %s)",
        (T1, T1, T2),
    )
    dbt.cur.execute(
        "CREATE TABLE gold.event_place AS SELECT * FROM gold.int_event_place__reading"
    )
    sql = f"SELECT source_event_id_place_id, raw_text, place_type, street_address FROM {BRONZE} ORDER BY 1"
    filled = [("1_P1", "12 Oak Street", "street_address", "12 Oak Street"), ("1_P2", None, None, None), ("9_P1", None, None, None)]  # fmt: skip
    for _ in range(2):  # a second run changes nothing
        dbt.cur.execute(dbt.render("{{ fill_blank_bronze_places() }}", this=BRONZE))
        assert dbt.query(sql).rows == filled

    places = "SELECT extraction_key, raw_text, place_type, place_city, place_state_code, geocode_query FROM gold.event_place ORDER BY 1"
    assert dbt.query(places).rows[0] == ("1_P1", None, None, None, None, None)
    # The mart's own key can be another id's: bronze ids get renumbered on a reload.
    dbt.cur.execute(
        f"UPDATE {MART} SET extraction_key = '77_P1' WHERE extraction_key = '1_P1'"
    )
    for _ in range(2):
        dbt.cur.execute(dbt.render("{{ fill_blank_event_places() }}", this=MART))
        assert dbt.query(places).rows == [
            ("1_P2", None, None, None, None, None),
            ("77_P1", "12 Oak Street", "street_address", "Exampleville", "AL", "12 Oak Street, Exampleville, AL"),
            ("9_P1", None, None, None, None, None),
        ]  # fmt: skip


def test_both_tables_fill_their_blank_places_when_they_are_built(dbt):
    for model, macro in (
        ("bronze_places_from_ai", "fill_blank_bronze_places"),
        ("event_place", "fill_blank_event_places"),
    ):
        hook = dbt.models[model].read_text().split("post_hook=", 1)[1]
        assert hook.lstrip('["').startswith(f"{{{{ {macro}() }}}}")
