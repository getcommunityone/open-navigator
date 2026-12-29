"""Older home addresses are replaced by their census tract (#5560).

Runs the real dbt SQL on a throwaway Postgres cluster made for this test; it never touches a configured database.
"""

import shutil
import subprocess
import uuid
from pathlib import Path

import jinja2
import psycopg2
import pytest

from ingestion.geocode import home_tracts
from ingestion.geocode.census_batch import CensusGeocodeResult

DBT = Path(__file__).resolve().parents[3] / "dbt_project"
BIN = next((p for v in ("17", "16") if (p := Path(f"/usr/lib/postgresql/{v}/bin")).joinpath("initdb").is_file()), None)
pytestmark = pytest.mark.skipif(BIN is None, reason="needs the Postgres server binaries for a throwaway cluster")


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("pg")
    sock = Path("/tmp") / f"pg5560-{uuid.uuid4().hex[:8]}"
    sock.mkdir()
    subprocess.run([BIN / "initdb", "-D", root / "data", "-U", "t", "-A", "trust"], check=True, capture_output=True)
    ctl = [BIN / "pg_ctl", "-D", root / "data", "-l", root / "log", "-w"]
    subprocess.run([*ctl, "-o", f"-k {sock} -c listen_addresses=''", "start"], check=True, capture_output=True)
    yield f"host={sock} user=t"
    subprocess.run([*ctl, "stop"], check=True, capture_output=True)
    shutil.rmtree(sock, ignore_errors=True)


ENV = jinja2.Environment(extensions=["jinja2.ext.do"])
NAMES = {"ref": lambda n: f"{'gold' if n.startswith('event_') else 'staging' if n.startswith('stg_') else 'bronze'}.{n}", "source": lambda s, n: f"{s}.{n}",
         "config": lambda **k: "", "target": {"database": "x"},
         "adapter": {"get_relation": lambda **k: True}}  # fmt: skip


def render(path: str, call: str = "") -> str:
    return ENV.from_string((DBT / path).read_text() + call).render(**NAMES)


SETUP = """
CREATE SCHEMA bronze; CREATE SCHEMA gold; CREATE SCHEMA staging;
CREATE TABLE bronze.bronze_places_from_ai (source_event_id int, source_event_id_place_id text, place_id text,
  raw_text text, normalized_address text, street_address text, city text, state_code text, geocode_query text,
  extracted_at timestamp);
CREATE TABLE bronze.bronze_decisions_from_ai (source_event_id int, primary_place_id text, place_refs jsonb,
  headline text, decision_statement text);
CREATE TABLE gold.event_place (event_place_id text, extraction_key text, analysis_id int, place_id text,
  raw_text text, normalized_address text, street_address text, geocode_query text,
  latitude float8, longitude float8, extracted_at timestamp, city text, place_city text,
  place_state_code text, state_code text);
CREATE TABLE gold.event_decision (event_decision_id text, analysis_id int, primary_place_id text, place_refs jsonb,
  headline text, decision_statement text, extracted_at timestamp);
CREATE TABLE bronze.place_geocode_cache (geocode_key text primary key, query_text text);
"""

PLACES = {  # slug: (street address, what the decision says)
    "12_oak_st": ("12 Oak Street", "Variance for a porch at a house"),
    "40_center_st": ("40 Center Street", "Public hearing on a setback"),
    "9_park_ave": ("9 Park Avenue", ""),
    "500_main_st": ("500 Main Street", "Approve a hotel development"),
    "7_elm_rd": ("7 Elm Road", "Liquor license for the home of a resident"),
}


@pytest.fixture
def url(server):
    name = f"t{uuid.uuid4().hex}"
    admin = psycopg2.connect(f"{server} dbname=postgres")
    admin.autocommit = True
    admin.cursor().execute(f"CREATE DATABASE {name}")
    admin.close()
    return f"{server} dbname={name}"


@pytest.fixture
def db(url):
    conn = psycopg2.connect(url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SETUP)
    for slug, (street, said) in PLACES.items():
        full = f"{street}, Mobile, AL"
        cur.execute("INSERT INTO bronze.bronze_places_from_ai VALUES (1,%s,%s,%s,%s,%s,'Mobile','AL',%s,now())",
                    [f"1_{slug}", slug, street, full, street, full])  # fmt: skip
        cur.execute("INSERT INTO gold.event_place VALUES (md5(%s),%s,77,%s,%s,%s,%s,%s,30.1,-88.1,now(),'Mobile','Mobile','AL','AL')",
                    [f"1_{slug}", f"1_{slug}", slug, street, full, street, full])  # fmt: skip
        cur.execute("INSERT INTO bronze.bronze_decisions_from_ai VALUES (1,%s,jsonb_build_array(%s::text),%s,'')",
                    [slug, slug, said])  # fmt: skip
        cur.execute("INSERT INTO gold.event_decision VALUES (%s,77,%s,jsonb_build_array(%s::text),%s,'',now())",
                    [slug, slug, slug, said])  # fmt: skip
        cur.execute("INSERT INTO bronze.place_geocode_cache VALUES (lower(%s), %s)", [full, full])
    cur.execute("INSERT INTO gold.event_place VALUES (md5('900_home_3_ash_ct'),'900_home_3_ash_ct',88,'home_3_ash_ct',"
                "'3 Ash Court',NULL,'3 Ash Court','3 Ash Court',30.2,-88.2,now(),'Mobile','Mobile','AL','AL')")  # fmt: skip
    cur.execute("CREATE VIEW staging.stg_places__home_address AS "
                + render("models/staging/stg_places__home_address.sql"))  # fmt: skip
    yield cur
    conn.close()


def mask(cur):
    for call in ("{{ mask_home_places() }}", "{{ mask_home_decision_refs() }}"):
        cur.execute(render("macros/mask_home_places.sql", call))


def test_a_numbered_address_is_a_home_unless_it_is_clearly_a_business(db):
    db.execute("SELECT DISTINCT place_id FROM staging.stg_places__home_address WHERE is_home ORDER BY 1")
    # "Center" and "Park" are street names, not businesses; a home word beats a business word.
    assert [r[0] for r in db.fetchall()] == ["12_oak_st", "40_center_st", "7_elm_rd", "9_park_ave", "home_3_ash_ct"]


def test_home_rows_lose_the_address_point_and_slug_and_stay_linked(db):
    mask(db)
    mask(db)  # a rebuild runs it again
    db.execute("SELECT * FROM gold.event_place WHERE street_address IS NULL")
    rows = db.fetchall()
    assert len(rows) == 5
    assert not any(w in str(rows).lower() for w in ("oak", "center", "park", "elm", "ash", "30.1", "30.2"))
    db.execute("SELECT count(*) FROM gold.event_decision d JOIN gold.event_place p "
               "ON p.analysis_id = d.analysis_id AND p.place_id = d.primary_place_id AND d.place_refs ? p.place_id")  # fmt: skip
    assert db.fetchone()[0] == 5
    db.execute("SELECT street_address FROM gold.event_place WHERE place_id = '500_main_st'")
    assert db.fetchone()[0] == "500 Main Street"
    db.execute("SELECT count(*) FROM bronze.bronze_places_from_ai WHERE street_address IS NOT NULL")
    assert db.fetchone()[0] == 5


def test_stored_home_addresses_are_copied_to_bronze_before_they_are_blanked(db):
    save = render("macros/mask_home_places.sql", "{{ save_home_places_to_bronze() }}")
    db.execute(save)
    mask(db)
    db.execute(save)  # a second run adds nothing
    db.execute("SELECT count(*), count(street_address) FROM bronze.place_home_address")
    assert db.fetchone() == (5, 5)


def test_cached_home_addresses_are_removed_and_the_business_one_stays(db):
    db.execute(render("macros/mask_home_places.sql", "{{ clear_home_geocode_cache() }}"))
    db.execute("SELECT query_text FROM bronze.place_geocode_cache")
    assert [r[0] for r in db.fetchall()] == ["500 Main Street, Mobile, AL"]


def test_the_job_stores_only_the_block_group_and_tract_and_removes_nothing(url, db):
    def geocode(addresses):
        return [CensusGeocodeResult(a.record_id, "Ash" in a.street, 30.1, -88.1, a.street) for a in addresses]

    counts = home_tracts.run(url, geocode=geocode, block_groups=lambda cur, points: {k: "010970001002" for k in points})
    assert counts == {"homes": 5, "with_tract": 1}
    db.execute("SELECT count(*), count(tract_geoid), max(tract_geoid), max(block_group_geoid) FROM bronze.place_home_tract")
    assert db.fetchone() == (5, 1, "01097000100", "010970001002")
    db.execute("SELECT count(*) FROM bronze.place_geocode_cache")
    assert db.fetchone()[0] == 5
    assert home_tracts.run(url, geocode=geocode, block_groups=lambda cur, points: {})["homes"] == 0
