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
    ('moved_9900005', '9900005', 'Moved', 'city', 'ZZ', 'Testland', 'https://moved.gov/', true),
    ('signin_9900006', '9900006', 'Signin', 'city', 'ZZ', 'Testland', 'https://signin.org', true),
    ('directory_9900007', '9900007', 'Directory', 'city', 'ZZ', 'Testland', 'http://www.city-data.com/x', true),
    ('league_9900008', '9900008', 'League', 'city', 'ZZ', 'Testland', 'https://league.example.org', true),
    ('encyclopedia_9900009', '9900009', 'Encyclopedia', 'city', 'ZZ', 'Testland', 'https://encyclopedia.org', true),
    ('police_9900010', '9900010', 'Chiefton', 'city', 'ZZ', 'Testland', 'https://chieftonpolice.gov', true),
    ('parish_9900011', '99011', 'Bayou Parish', 'county', 'ZZ', 'Testland', 'https://bayoupolicejury.com', true),
    ('weak_9900012', '9900012', 'Weakly', 'city', 'ZZ', 'Testland', 'https://othertown.gov', true),
    ('agreed_9900013', '9900013', 'Agreed', 'city', 'ZZ', 'Testland', 'https://agr.org', true),
    ('inside_9900014', '9900014', 'Inside', 'city', 'ZZ', 'Testland', 'https://bigcounty.gov', true),
    ('twin_9900015', '9900015', 'Twin', 'city', 'ZZ', 'Testland', 'https://twin.gov', true),
    ('twin_9900000016', '9900000016', 'Twin', 'town', 'ZZ', 'Testland', 'https://www.twin.gov/', true),
    ('sold_9900017', '9900017', 'Sold', 'city', 'ZZ', 'Testland', 'https://sold.org', true),
    ('village_9900018', '9900018', 'Hamlet', 'city', 'NY', 'New York', 'https://townofhamletny.gov', true),
    ('bought_9900019', '9900019', 'Bought', 'city', 'ZZ', 'Testland', 'https://bought.org', true),
    ('unread_9900020', '9900020', 'Unread', 'city', 'ZZ', 'Testland', 'https://unread.org', true),
    ('inner_9900021', '9900021', 'Inner', 'city', 'ZZ', 'Testland', 'https://inner.gov/towns/inner.htm', true),
    ('elsewhere_9900022', '9900022', 'Elsewhere', 'city', 'ZZ', 'Testland', 'https://elsewhere.gov', true),
    ('same_9900100023', '9900100023', 'Samename', 'town', 'ZZ', 'Testland', 'https://samename-firstzz.gov', true),
    ('same_9900200024', '9900200024', 'Samename', 'town', 'ZZ', 'Testland', 'https://samename.gov', true),
    ('reviewed_9900025', '9900025', 'Reviewed', 'city', 'ZZ', 'Testland', 'https://reviewed.gov', true),
    ('unnamed_9900026', '9900026', 'Unnamed', 'city', 'ZZ', 'Testland', 'https://unnamed.org', true),
    ('refuses_9900027', '9900027', 'Refuses', 'city', 'ZZ', 'Testland', 'https://refuses.gov', true),
    ('closed_9900028', '9900028', 'Closed', 'city', 'ZZ', 'Testland', 'https://closed.org', true),
    ('archived_9900029', '9900029', 'Archived', 'city', 'ZZ', 'Testland', 'https://archived.org', true),
    ('oldcopy_9900030', '9900030', 'Oldcopy', 'city', 'ZZ', 'Testland', 'https://oldcopy.org', true),
    ('testville_schools_9900031', '9900031', 'Testville Schools', 'school_district', 'ZZ', 'Testland',
     'https://testville.gov', true),
    ('dayschool_9900032', '9900032', 'Day School', 'school_district', 'BI', null, 'https://dayschool.gov', false),
    ('merged_9900033', '9900033', 'Merged', 'city', 'ZZ', 'Testland', 'https://merged.gov', true),
    ('merged_9900000034', '9900000034', 'Merged', 'town', 'ZZ', 'Testland', 'https://merged.gov', true),
    ('lakecity_9900035', '9900035', 'Lake City', 'city', 'ZZ', 'Testland', 'https://lake-city.gov', true),
    ('lakevalley_9900000036', '9900000036', 'Lake Valley', 'town', 'ZZ', 'Testland', 'https://lake-city.gov', true),
    ('orchard_9900037', '9900037', 'Orchard', 'city', 'ZZ', 'Testland', 'https://orchardtwp.gov', true),
    ('orchard_9900000038', '9900000038', 'Orchard', 'town', 'ZZ', 'Testland', 'https://orchardtwp.gov', true),
    ('huron_9900000039', '9900000039', 'Huron', 'town', 'ZZ', 'Testland', 'https://hurontownship.gov', true),
    ('huron_9900000040', '9900000040', 'Huron Charter', 'town', 'ZZ', 'Testland', 'https://hurontownship.gov', true),
    ('first_99001', '99001', 'First County', 'county', 'ZZ', 'Testland', null, true),
    ('second_99002', '99002', 'Second County', 'county', 'ZZ', 'Testland', null, true);
-- the Census counts Merged town as one government with Merged city
ALTER TABLE jurisdictions ADD COLUMN funcstat text;
UPDATE jurisdictions SET funcstat = CASE jurisdiction_id WHEN 'merged_9900000034' THEN 'C' ELSE 'A' END;
CREATE TEMP TABLE stg_jurisdiction_url_check (jurisdiction_id text, url text, checked_at timestamptz,
    is_checked boolean, is_working boolean, final_url text);
INSERT INTO stg_jurisdiction_url_check VALUES
    ('testville_9900001', 'http://www.Testville.gov/', '2026-12-20T00:00Z', true, true, 'https://testville.gov/home'),
    ('testville_9900001', 'https://testville.gov', '2026-12-22T00:00Z', false, null, null),
    ('deadlink_9900002', 'https://deadlink.gov', '2026-12-01T00:00Z', true, true, 'https://deadlink.gov'),
    ('deadlink_9900002', 'https://deadlink.gov', '2026-12-20T00:00Z', true, false, null),
    ('cdp_9900003', 'https://crossroads.gov', '2026-12-20T00:00Z', true, true, 'https://crossroads.gov'),
    ('neighbour_9900004', 'https://nexttown.gov', '2026-12-20T00:00Z', true, true, 'https://nexttown.gov'),
    ('moved_9900005', 'http://moved.example.com', '2026-12-21T00:00Z', true, true, 'https://www.moved.gov'),
    ('moved_9900005', 'https://moved.gov', '2026-12-20T00:00Z', true, true, 'https://www.moved.gov/Home'),
    ('signin_9900006', 'https://signin.org', '2026-12-20T00:00Z', true, true, 'https://accounts.google.com/v3/signin'),
    ('directory_9900007', 'http://www.city-data.com/x', '2026-12-20T00:00Z', true, true, 'http://www.city-data.com/x'),
    ('league_9900008', 'https://league.example.org', '2026-12-20T00:00Z', true, true, 'https://league.example.org'),
    ('sold_9900017', 'https://sold.org', '2026-12-20T00:00Z', true, true, 'https://www.visitsold.com');
INSERT INTO stg_jurisdiction_url_check
    SELECT jurisdiction_id, website_url, '2026-12-20T00:00Z', true, true, website_url FROM jurisdictions
    WHERE right(jurisdiction_id, 2)::int BETWEEN 9 AND 26 AND website_url IS NOT NULL
      AND jurisdiction_id NOT IN ('sold_9900017', 'elsewhere_9900022');
INSERT INTO stg_jurisdiction_url_check VALUES
    ('elsewhere_9900022', 'https://elsewhere.gov', '2026-12-20T00:00Z', true, true, 'https://sharedpage.gov/');
-- every page was read and named its place, except: Unread; Unnamed and Weakly, whose pages didn't name them; and Bought, where an ordinary check has passed it again since
ALTER TABLE stg_jurisdiction_url_check ADD COLUMN source text;
INSERT INTO stg_jurisdiction_url_check
    SELECT jurisdiction_id, website_url, '2026-12-19T00:00Z', true, jurisdiction_id <> 'bought_9900019', website_url,
           CASE WHEN jurisdiction_id IN ('unnamed_9900026', 'weak_9900012') THEN 'page_read' ELSE 'page_named' END
    FROM jurisdictions WHERE website_url IS NOT NULL AND jurisdiction_id NOT IN ('unread_9900020', 'neighbour_9900004');
ALTER TABLE stg_jurisdiction_url_check ADD COLUMN status_code integer;
ALTER TABLE stg_jurisdiction_url_check ADD COLUMN error text;
-- both sites turn automated visits away: on a government name that still shows the site is up
INSERT INTO stg_jurisdiction_url_check VALUES
    ('refuses_9900027', 'https://refuses.gov', '2026-12-21T00:00Z', false, false, null, 'page_read', 403, 'host_blocked'),
    ('testville_schools_9900031', 'https://testville.gov', '2026-12-21T00:00Z', true, true, 'https://testville.gov/', null, 200, null),
    ('dayschool_9900032', 'https://dayschool.gov', '2026-12-21T00:00Z', true, true, 'https://dayschool.gov/', null, 200, null),
    ('merged_9900033', 'https://merged.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('merged_9900000034', 'https://merged.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('lakecity_9900035', 'https://lake-city.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('lakevalley_9900000036', 'https://lake-city.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('orchard_9900037', 'https://orchardtwp.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('orchard_9900000038', 'https://orchardtwp.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('huron_9900000039', 'https://hurontownship.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('huron_9900000040', 'https://hurontownship.gov', '2026-12-21T00:00Z', true, true, null, null, 200, null),
    ('closed_9900028', 'https://closed.org', '2026-12-21T00:00Z', true, false, null, 'page_read', 403, null),
    ('archived_9900029', 'https://archived.org', '2026-12-21T00:00Z', true, false, null, 'home_line', 403, null),
    ('archived_9900029', 'https://archived.org', '2026-12-22T00:00Z', true, false, 'https://archived.org/', 'archive_named', 200, 'archive_copy: 2026-10-17'),
    ('oldcopy_9900030', 'https://oldcopy.org', '2026-12-22T00:00Z', true, false, 'https://oldcopy.org/', 'archive_read', 200, 'archive_copy: 2024-06-19');
CREATE TEMP TABLE open_data_left_out (left_out_id text, jurisdiction_id text, what text, address text, reason text,
    governing_body_id text);
INSERT INTO open_data_left_out VALUES
    ('1', 'reviewed_9900025', 'website', 'http://www.reviewed.gov/', 'another place', null),
    ('2', 'moved_9900005', 'website', 'https://an-older-address.gov', 'no longer its address', null),
    ('3', 'agreed_9900013', 'bodies', null, 'another place', null),
    ('4', 'testville_9900001', 'body', null, 'a private board', 'b14');
CREATE TEMP TABLE int_jurisdiction_websites (jurisdiction_id text, website_url text, website_source text,
    website_record_key text);
INSERT INTO int_jurisdiction_websites VALUES
    ('testville_9900001', 'https://testville.gov', 'league', 'tml|1'),
    ('testville_9900001', 'https://www.testville.gov/', 'gsa', 'gsa|1'),
    ('league_9900008', 'https://league.example.org', 'league', 'tml|2'),
    ('encyclopedia_9900009', 'https://encyclopedia.org', 'wikipedia', 'wikipedia|1'),
    ('encyclopedia_9900009', 'https://encyclopedia.org', 'naco', 'naco|1'),
    ('agreed_9900013', 'https://agr.org', 'wikipedia', 'wikipedia|2');
INSERT INTO int_jurisdiction_websites
    SELECT jurisdiction_id, website_url, CASE WHEN jurisdiction_id ~ '^(weak|agreed)' THEN 'wikidata' ELSE 'gsa' END, 'x|1'
    FROM jurisdictions WHERE jurisdiction_id !~ '^(testville|league|encyclopedia)';
CREATE TEMP TABLE jurisdiction_meeting_source (jurisdiction_id text, platform text, url text, last_ok_at timestamptz,
    last_status text);
INSERT INTO jurisdiction_meeting_source VALUES
    ('testville_9900001', 'legistar', 'https://testville.legistar.com', '2026-12-10T00:00Z', 'ok'),
    ('testville_9900001', 'granicus', 'https://old.granicus.com', '2026-12-01T00:00Z', 'ok'),
    ('testville_9900001', 'zoom_recording', 'https://zoom.us/rec/share/x', '2026-12-15T00:00Z', 'ok'),
    ('testville_9900001', 'swagit', 'https://testville.swagit.com', '2026-12-16T00:00Z', 'ok'),
    ('testville_9900001', 'youtube', 'https://www.youtube.com/@testville', '2026-12-15T00:00Z', 'blocked');
CREATE TEMP TABLE public_school (nces_district_id text, state_code text, state text);
INSERT INTO public_school VALUES ('9900032', 'NM', 'New Mexico'), ('9900031', 'NM', 'New Mexico');
CREATE TEMP TABLE int_jurisdictions (jurisdiction_id text, open_states_jurisdiction_id text);
INSERT INTO int_jurisdictions VALUES
    ('testville_9900001', 'ocd-jurisdiction/country:us/state:zz/place:testville/government');
CREATE TEMP TABLE jurisdiction_county (jurisdiction_id text, county_geoid text);
INSERT INTO jurisdiction_county VALUES ('testville_9900001', '99001'), ('same_9900100023', '99001'),
    ('same_9900200024', '99002');
CREATE TEMP TABLE governing_body (governing_body_id text, jurisdiction_id text, body_name text, body_type text,
    body_group text, is_primary boolean, name_source text);
INSERT INTO governing_body VALUES
    ('b1', 'testville_9900001', 'City Council', 'council', 'governing', true, 'source'),
    ('b2', 'testville_9900001', 'Planning Commission', 'planning_commission', 'board_commission', false, 'observed'),
    ('b3', 'testville_9900001', 'School Board', 'school_board', 'governing', false, 'default'),
    ('b4', 'testville_9900001', 'Test Resident Questions for Council', 'board', 'board_commission', false, 'observed'),
    ('b5', 'testville_9900001', 'Marina Committee', 'committee', 'committee', false, 'observed'),
    ('b6', 'testville_9900001', 'City Council Workshop', 'council', 'governing', false, 'source'),
    ('b7', 'testville_9900001', 'City Clerk', 'board', 'board_commission', false, 'source'),
    ('b8', 'testville_9900001', 'Arts Board - DO NOT USE', 'board', 'board_commission', false, 'source'),
    ('b9', 'testville_9900001', 'Committee of the Whole', 'council', 'governing', true, 'source'),
    ('b10', 'testville_9900001', 'County Council', 'board', 'board_commission', false, 'source'),
    ('b11', 'testville_9900001', 'Testville Marina Committee', 'committee', 'committee', false, 'source'),
    ('b12', 'testville_9900001', 'City-County Arts Board', 'board', 'board_commission', false, 'source'),
    ('b14', 'testville_9900001', 'Symphony Board', 'board', 'board_commission', false, 'source'),
    ('b15', 'testville_9900001', 'Municipal Court', 'board', 'board_commission', false, 'source'),
    ('b16', 'testville_9900001', 'Hearing Examiner', 'board', 'board_commission', false, 'source'),
    ('b17', 'parish_9900011', 'BC Energy Committee', 'committee', 'committee', false, 'source'),
    ('b13', 'agreed_9900013', 'City Council', 'council', 'governing', true, 'source');
CREATE TEMP TABLE body_membership (body_membership_id text, governing_body_id text, person_id text, member_name text,
    role text, role_title text, district text, start_date date, end_date date, is_current boolean, source_url text);
INSERT INTO body_membership VALUES
    ('m1', 'b1', 'p1', 'Test Member One', 'mayor', 'Mayor', null, null, null, true, 'https://testville.gov/council'),
    ('m2', 'b1', 'p2', 'Test Member Two', 'council_member', null, '2', null, null, true, 'https://testville.gov/council'),
    ('m3', 'b1', 'p3', 'Not A Government Page', 'council_member', null, null, null, null, true, 'https://notgov.com/x.gov'),
    ('m4', 'b1', 'p4', 'Former Member', 'council_member', null, null, null, null, false, 'https://testville.gov/council'),
    ('m5', 'b1', 'tml:5', 'Unlicensed List', 'mayor', null, null, null, null, true, 'https://testville.gov/council'),
    ('m6', 'b1', 'p6', 'Never Checked', 'council_member', null, null, null, null, true, 'https://testville.gov/council'),
    ('m7', 'b1', 'p7', 'Test Student', 'member', 'High School Student Representative', null, null, null, true,
     'https://testville.gov/council');
CREATE TEMP TABLE person_government_term (person_id text, verified_on date);
INSERT INTO person_government_term VALUES ('p1', '2026-12-01'), ('p1', '2026-12-05'), ('p2', '2026-12-05'),
    ('p3', '2026-12-05'), ('p4', '2026-12-05'), ('p7', '2026-12-05'), ('tml:5', '2026-12-05'), ('p6', null);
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
    ('d5', 1, 'D004', 'Presentation on public surveillance technology', 'Discussion only', now()),
    ('d6', 2, 'D002', 'Ambulance service contract', 'Discussed', now());
CREATE TEMP TABLE event_uncontested_item (event_uncontested_item_id text, event_meeting_id integer, item_id text,
    headline text, outcome text);
INSERT INTO event_uncontested_item VALUES
    ('u1', 1, 'U001', 'License plate reader contract renewed', 'Approved'),
    ('u2', 1, 'U002', 'Ambulance purchase', 'Approved'),
    ('u3', 2, 'U001', 'Ambulance service contract approved', 'Approved');
CREATE TEMP TABLE event_meeting_jurisdiction (event_meeting_id integer, jurisdiction_id text);
INSERT INTO event_meeting_jurisdiction VALUES (1, 'testville_9900001');
CREATE TEMP TABLE meeting_body (event_meeting_id integer, governing_body_id text, source text, pattern_id text);
INSERT INTO meeting_body VALUES (1, 'b1', 'youtube', 'city_council'), (null, 'b2', 'document', 'planning_commission'),
    (null, 'b4', 'youtube', 'city_council'), (null, 'b5', 'youtube', 'generic_committee'),
    (null, 'b5', 'platform', 'generic_committee');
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
    # Left out: Neighbour, whose check opened another town's site; Signin, which ended on a Google sign-in; Directory, which
    # isn't the town's own page; Chiefton, whose site is the police's; Weakly, one editable list with another name in the
    # address and on the page; Inside, which has its county's site; Testville Schools, listed under the city's site; both
    # Twins, who can't share one; Sold, whose address now opens a visitor site;
    # Hamlet, a village with the site of the town around it; Bought, whose page was taken over, whatever an ordinary check said
    # later; Unread; Inner, a page inside another site; Elsewhere, which now leads to a page that isn't its own; the second
    # Samename, whose address doesn't say which one it is; Reviewed, on the reviewed list; Closed, which turns us away and isn't on a
    # government name; Oldcopy, known only from archive.org's copy of 2024.
    # Of two places with one address, the one it plainly belongs to keeps it: Merged city (its town is the same government),
    # Lake City (not Lake Valley) and Orchard township. Twins can't be told apart, nor can Huron and Huron Charter.
    # Kept: Refuses, a government name that turns automated visits away; Archived, whose recent copy on
    # archive.org names it, dated the day of that copy. League and Encyclopedia. A government's own address is a public fact, whoever's list we found it in.
    assert _rows(built, "SELECT jurisdiction_id, ocd_id, fips, website_url, agenda_portal_url, platform, "
                        "video_archive_url, verified_date::text FROM us_local_jurisdictions_portals ORDER BY 1") == [
        ("agreed_9900013", None, None, "https://agr.org", None, None, None, "2026-12-20"),
        ("archived_9900029", None, None, "https://archived.org", None, None, None, "2026-10-17"),
        ("dayschool_9900032", None, None, "https://dayschool.gov", None, None, None, "2026-12-21"),
        ("encyclopedia_9900009", None, None, "https://encyclopedia.org", None, None, None, "2026-12-20"),
        ("lakecity_9900035", None, None, "https://lake-city.gov", None, None, None, "2026-12-21"),
        ("league_9900008", None, None, "https://league.example.org", None, None, None, "2026-12-20"),
        ("merged_9900033", None, None, "https://merged.gov", None, None, None, "2026-12-21"),
        ("moved_9900005", None, None, "https://moved.gov/", None, None, None, "2026-12-20"),
        ("orchard_9900000038", None, None, "https://orchardtwp.gov", None, None, None, "2026-12-21"),
        ("parish_9900011", None, None, "https://bayoupolicejury.com", None, None, None, "2026-12-20"),
        ("refuses_9900027", None, None, "https://refuses.gov", None, None, None, "2026-12-21"),
        ("same_9900100023", None, "99001", "https://samename-firstzz.gov", None, None, None, "2026-12-20"),
        ("testville_9900001", "ocd-division/country:us/state:zz/place:testville", "99001", "https://testville.gov",
         "https://testville.legistar.com", "legistar", "https://testville.swagit.com", "2026-12-10")]
    # a Bureau of Indian Education school is filed under "BI"; the row shows the state it stands in, and no other row changes
    assert _rows(built, "SELECT jurisdiction_id, state_code, state FROM us_local_jurisdictions_portals "
                        "WHERE state_code <> 'ZZ'") == [("dayschool_9900032", "NM", "New Mexico")]


@pytest.mark.db
def test_a_body_no_record_names_is_left_out(built):
    # b4 is known only from video titles, which can name a resident or be filed under the wrong town; b5 is on the
    # government's own meeting portal too; b6 is a meeting, b7 a staff office, b8 a retired entry, b9 a committee called the
    # council, b10 a county's body, b11 is b5 again, b13's place and b14 are on the
    # reviewed list, b15 is a court and b16 one person's office
    assert _rows(built, "SELECT governing_body_id FROM us_local_governing_bodies ORDER BY 1") == [
        ("b1",), ("b12",), ("b17",), ("b2",), ("b5",)]
    # the county's initials come off the front of a name
    assert _rows(built, "SELECT body_name FROM us_local_governing_bodies WHERE governing_body_id = 'b17'") == [("Energy Committee",)]


@pytest.mark.db
def test_officials_need_a_government_page_a_check_and_a_government_email(built):
    assert _rows(built, "SELECT body_membership_id, email, as_of_date::text FROM us_local_officials_roster "
                        "ORDER BY 1") == [("m1", "mayor@testville.gov", "2026-12-05"), ("m2", None, "2026-12-05")]


@pytest.mark.db
def test_topic_words_find_the_subject_once_and_skip_discussion(built):
    # d6 was only discussed, so it must not hide u3, the approved item for the same contract
    assert _rows(built, "SELECT alpr_decision_id FROM alpr_decision ORDER BY 1") == [("d1",), ("d4",)]
    assert _rows(built, "SELECT health_decision_id FROM health_decision ORDER BY 1") == [
        ("d3",), ("u2",), ("u3",)]


@pytest.mark.db
def test_only_checked_decisions_in_a_known_place_are_published(built):
    assert _rows(built, "SELECT alpr_decision_id, governing_body_id FROM local_action_index_flock_alpr") == [("d1", "b1")]
    assert _rows(built, "SELECT data_center_decision_id, expiration_date::text FROM local_action_index_data_centers") == [
        ("dc1", "2027-05-02")]
    assert _rows(built, "SELECT health_decision_id, health_topic FROM local_action_index_health") == [
        ("d3", "water_fluoridation")]
