"""Open data tables (#5964): the rendered dbt models publish only checked, public-role, government-sourced rows.

Real Postgres (tests/db/conftest.py). Every row is a test-only stand-in: no real place, person or decision.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest
import yaml

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
MARTS = DBT / "models/marts"

SOURCES = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TEMP TABLE jurisdictions (jurisdiction_id text, geoid text, display_name text, jurisdiction_type text,
    state_code text, state_name text, website_url text, is_government boolean);
INSERT INTO jurisdictions VALUES
    ('testville_9900001', '9900001', 'Testville', 'city', 'ZZ', 'Testland', 'https://testville.gov', true),
    ('deadlink_9900002', '9900002', 'Deadlink', 'city', 'ZZ', 'Testland', 'https://deadlink.gov', true),
    ('cdp_9900003', '9900003', 'Crossroads', 'city', 'ZZ', 'Testland', 'https://crossroads.gov', false),
    ('neighbour_9900004', '9900004', 'Neighbour', 'city', 'ZZ', 'Testland', 'https://neighbour.gov', true),
    ('moved_9900005', '9900005', 'Moved', 'city', 'ZZ', 'Testland', 'https://moved.gov/', true);
CREATE TEMP TABLE int_jurisdiction_website_check_latest (jurisdiction_id text, website_checked_at timestamptz,
    website_status integer, checked_url text, latest_working_url text);
INSERT INTO int_jurisdiction_website_check_latest VALUES
    ('testville_9900001', '2026-12-20T00:00Z', 200, 'http://www.Testville.gov/', 'https://testville.gov/home'),
    ('deadlink_9900002', '2026-12-20T00:00Z', 404, 'https://deadlink.gov', null),
    ('cdp_9900003', '2026-12-20T00:00Z', 200, 'https://crossroads.gov', 'https://crossroads.gov'),
    ('neighbour_9900004', '2026-12-20T00:00Z', 200, 'https://nexttown.gov', 'https://nexttown.gov'),
    ('moved_9900005', '2026-12-20T00:00Z', 200, 'http://moved.example.com', 'https://www.moved.gov');
CREATE TEMP TABLE jurisdiction_meeting_source (jurisdiction_id text, platform text, url text, last_ok_at timestamptz,
    last_status text);
INSERT INTO jurisdiction_meeting_source VALUES
    ('testville_9900001', 'legistar', 'https://testville.legistar.com', '2026-12-10T00:00Z', 'ok'),
    ('testville_9900001', 'granicus', 'https://old.granicus.com', '2026-12-01T00:00Z', 'ok'),
    ('testville_9900001', 'youtube', 'https://www.youtube.com/@testville', '2026-12-15T00:00Z', 'blocked');
CREATE TEMP TABLE int_jurisdictions (jurisdiction_id text, open_states_jurisdiction_id text);
INSERT INTO int_jurisdictions VALUES
    ('testville_9900001', 'ocd-jurisdiction/country:us/state:zz/place:testville/government');
CREATE TEMP TABLE jurisdiction_county (jurisdiction_id text, county_geoid text);
INSERT INTO jurisdiction_county VALUES ('testville_9900001', '99001');
CREATE TEMP TABLE governing_body (governing_body_id text, jurisdiction_id text, body_name text, body_type text,
    body_group text, is_primary boolean, name_source text);
INSERT INTO governing_body VALUES
    ('b1', 'testville_9900001', 'City Council', 'council', 'governing', true, 'source'),
    ('b2', 'testville_9900001', 'Planning Commission', 'planning_commission', 'board_commission', false, 'observed'),
    ('b3', 'testville_9900001', 'School Board', 'school_board', 'governing', false, 'default');
CREATE TEMP TABLE body_membership (body_membership_id text, governing_body_id text, person_id text, member_name text,
    role text, role_title text, district text, start_date date, end_date date, is_current boolean, source_url text);
INSERT INTO body_membership VALUES
    ('m1', 'b1', 'p1', 'Test Member One', 'mayor', 'Mayor', null, null, null, true, 'https://testville.gov/council'),
    ('m2', 'b1', 'p2', 'Test Member Two', 'council_member', null, '2', null, null, true, 'https://testville.gov/council'),
    ('m3', 'b1', 'p3', 'Not A Government Page', 'council_member', null, null, null, null, true, 'https://notgov.com/x.gov'),
    ('m4', 'b1', 'p4', 'Former Member', 'council_member', null, null, null, null, false, 'https://testville.gov/council'),
    ('m5', 'b1', 'tml:5', 'Unlicensed List', 'mayor', null, null, null, null, true, 'https://testville.gov/council'),
    ('m6', 'b1', 'p6', 'Never Checked', 'council_member', null, null, null, null, true, 'https://testville.gov/council');
CREATE TEMP TABLE person_government_term (person_id text, verified_on date);
INSERT INTO person_government_term VALUES ('p1', '2026-12-01'), ('p1', '2026-12-05'), ('p2', '2026-12-05'),
    ('p3', '2026-12-05'), ('p4', '2026-12-05'), ('tml:5', '2026-12-05'), ('p6', null);
CREATE TEMP TABLE contact_official (id text, email text, is_current boolean);
INSERT INTO contact_official VALUES ('p1', 'mayor@testville.gov', true), ('p2', 'member.two@example.com', true);
CREATE TEMP TABLE int_preferred_event_analysis (analysis_id text);
INSERT INTO int_preferred_event_analysis VALUES ('a1'), ('a2');
CREATE TEMP TABLE int_event_meeting_key (event_meeting_id integer, analysis_source_id text);
INSERT INTO int_event_meeting_key VALUES (1, 'a1'), (2, 'a2');
CREATE TEMP TABLE event_meeting (event_meeting_id integer, video_id text, meeting_date text, event_date text,
    jurisdiction_name text, state_code text, state text, extracted_at timestamp);
INSERT INTO event_meeting VALUES
    (1, 'v1', '2026-11-02', null, 'Testville', 'ZZ', 'Testland', '2026-11-03'),
    (2, 'v2', '2026-11-09', null, 'Nowhere', 'ZZ', 'Testland', '2026-11-10');
CREATE TEMP TABLE event_decision (event_decision_id text, analysis_id integer, decision_id text, headline text,
    outcome text, extracted_at timestamp);
INSERT INTO event_decision VALUES
    ('d1', 1, 'D001', 'Renew the license plate reader contract', 'Approved', now()),
    ('d2', 1, 'D002', 'Permit for the Flock family barn', 'Approved', now()),
    ('d3', 1, 'D003', 'End water fluoridation', 'Denied', now()),
    ('d4', 2, 'D001', 'Buy Flock Safety cameras', 'Approved', now()),
    ('d5', 1, 'D004', 'Presentation on public surveillance technology', 'Discussion only', now());
CREATE TEMP TABLE event_uncontested_item (event_uncontested_item_id text, event_meeting_id integer, item_id text,
    headline text, outcome text);
INSERT INTO event_uncontested_item VALUES
    ('u1', 1, 'U001', 'License plate reader contract renewed', 'Approved'),
    ('u2', 1, 'U002', 'Ambulance purchase', 'Approved');
CREATE TEMP TABLE event_meeting_jurisdiction (event_meeting_id integer, jurisdiction_id text);
INSERT INTO event_meeting_jurisdiction VALUES (1, 'testville_9900001');
CREATE TEMP TABLE meeting_body (event_meeting_id integer, governing_body_id text);
INSERT INTO meeting_body VALUES (1, 'b1');
CREATE TEMP TABLE data_center_decision (data_center_decision_id text, event_meeting_id integer, meeting_date date);
INSERT INTO data_center_decision VALUES ('dc1', 1, '2026-11-02'), ('op1', null, '2026-11-02');
"""

REVIEW = [
    {"decision_id": "d1", "topic": "license_plate_readers", "action_stage": "contract_renewal",
     "technology_tag": "license_plate_reader"},
    {"decision_id": "d4", "topic": "license_plate_readers", "action_stage": "contract_new",
     "technology_tag": "license_plate_reader"},
    {"decision_id": "dc1", "topic": "data_centers", "action_stage": "moratorium", "expiration_date": "2027-05-02"},
    {"decision_id": "op1", "topic": "data_centers", "action_stage": "moratorium"},
    {"decision_id": "d3", "topic": "public_health", "action_stage": "ordinance", "health_topic": "water_fluoridation"},
]


def _render(name: str) -> str:
    env = jinja2.Environment()
    macros = {"config": lambda **_: "", "ref": lambda n: n}
    env.globals.update(macros)
    source = "".join((DBT / "macros" / f"{m}.sql").read_text() for m in ("topic_decision", "open_data"))
    return env.from_string(source + (MARTS / f"{name}.sql").read_text()).render()


@pytest.fixture(scope="module")
def built(seeded_db):
    """Cursor on a database where every open data model is built as declared: types and primary keys included."""
    seed = yaml.safe_load((DBT / "seeds/_schema_decision_review.yml").read_text())["seeds"][0]
    types = seed["config"]["column_types"]
    schema = {m["name"]: m for f in ("open_data", "topic_decision")
              for m in yaml.safe_load((MARTS / f"_schema_{f}.yml").read_text())["models"]}
    with psycopg2.connect(seeded_db) as conn, conn.cursor() as cur:
        cur.execute(SOURCES)
        cur.execute(f"CREATE TEMP TABLE decision_review ({', '.join(f'{c} {t}' for c, t in types.items())})")
        common = {"outcome": "approved", "official_source_url": "https://testville.gov/minutes.pdf",
                  "source_type": "minutes", "verified_date": "2026-12-01"}
        for row in REVIEW:
            row = {**common, **row}
            cur.execute(f"INSERT INTO decision_review ({', '.join(row)}) VALUES ({', '.join(['%s'] * len(row))})",
                        list(row.values()))
        for name in ("alpr_decision", "health_decision", "us_local_jurisdictions_portals", "us_local_governing_bodies",
                     "us_local_officials_roster", "local_action_index_flock_alpr", "local_action_index_data_centers",
                     "local_action_index_health"):
            cur.execute(f"CREATE TEMP TABLE {name} AS {_render(name)}")
            cur.execute("SELECT attname, format_type(atttypid, atttypmod) FROM pg_attribute "
                        "WHERE attrelid = %s::regclass AND attnum > 0 ORDER BY attnum", (name,))
            assert cur.fetchall() == [(c["name"], c["data_type"]) for c in schema[name]["columns"]], name
            for column in schema[name]["columns"]:
                for constraint in column.get("constraints", []):
                    kind = "PRIMARY KEY" if constraint["type"] == "primary_key" else None
                    cur.execute(f"ALTER TABLE {name} ADD PRIMARY KEY ({column['name']})" if kind else
                                f"ALTER TABLE {name} ALTER {column['name']} SET NOT NULL")
        yield cur


def _rows(cur, sql):
    cur.execute(sql)
    return cur.fetchall()


@pytest.mark.db
def test_only_governments_with_a_working_link(built):
    # Neighbour's check opened another town's site, so its own address was never seen to work; Moved's landed on the new one.
    assert _rows(built, "SELECT jurisdiction_id, ocd_id, fips, website_url, agenda_portal_url, platform, "
                        "video_archive_url, verified_date::text FROM us_local_jurisdictions_portals ORDER BY 1") == [
        ("moved_9900005", None, None, "https://moved.gov/", None, None, None, "2026-12-20"),
        ("testville_9900001", "ocd-division/country:us/state:zz/place:testville", "99001", "https://testville.gov",
         "https://testville.legistar.com", "legistar", None, "2026-12-10")]


@pytest.mark.db
def test_a_body_no_record_names_is_left_out(built):
    assert _rows(built, "SELECT governing_body_id FROM us_local_governing_bodies ORDER BY 1") == [("b1",), ("b2",)]


@pytest.mark.db
def test_officials_need_a_government_page_a_check_and_a_government_email(built):
    assert _rows(built, "SELECT body_membership_id, email, as_of_date::text FROM us_local_officials_roster "
                        "ORDER BY 1") == [("m1", "mayor@testville.gov", "2026-12-05"), ("m2", None, "2026-12-05")]


@pytest.mark.db
def test_topic_words_find_the_subject_once_and_skip_discussion(built):
    assert _rows(built, "SELECT alpr_decision_id FROM alpr_decision ORDER BY 1") == [("d1",), ("d4",)]
    assert _rows(built, "SELECT health_decision_id FROM health_decision ORDER BY 1") == [("d3",), ("u2",)]


@pytest.mark.db
def test_only_checked_decisions_in_a_known_place_are_published(built):
    assert _rows(built, "SELECT alpr_decision_id, governing_body_id FROM local_action_index_flock_alpr") == [("d1", "b1")]
    assert _rows(built, "SELECT data_center_decision_id, expiration_date::text FROM local_action_index_data_centers") == [
        ("dc1", "2027-05-02")]
    assert _rows(built, "SELECT health_decision_id, health_topic FROM local_action_index_health") == [
        ("d3", "water_fluoridation")]
