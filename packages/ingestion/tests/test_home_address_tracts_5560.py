"""Older home addresses are replaced by their census tract (#5560).

Runs the real dbt SQL on a throwaway Postgres cluster made for this test; it never touches a configured database.
"""

import hashlib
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
  place_type text, raw_text text, normalized_address text, street_address text, city text, state_code text,
  geocode_query text, extracted_at timestamp);
CREATE TABLE bronze.bronze_decisions_from_ai (source_event_id int, primary_place_id text, place_refs jsonb,
  headline text, decision_statement text);
CREATE TABLE gold.event_place (event_place_id text, extraction_key text, analysis_id int, place_id text,
  place_type text, raw_text text, normalized_address text, street_address text, geocode_query text,
  latitude float8, longitude float8, extracted_at timestamp, city text, place_city text,
  place_state_code text, state_code text, PRIMARY KEY (event_place_id, extracted_at), UNIQUE (extraction_key, extracted_at));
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
READ_AT = "2026-12-01"
HOMES = {*PLACES, "home_3_ash_ct"} - {"500_main_st"}


@pytest.fixture
def url(server):
    name = f"t{uuid.uuid4().hex}"
    admin = psycopg2.connect(f"{server} dbname=postgres")
    admin.autocommit = True
    admin.cursor().execute(f"CREATE DATABASE {name}")
    admin.close()
    return f"{server} dbname={name}"


def add_stored(cur, slug, street, *, kind="street_address", raw=None, city="Mobile", read_at=READ_AT, analysis=77):
    cur.execute("INSERT INTO gold.event_place VALUES (md5(%s),%s,%s,%s,%s,%s,%s,%s,%s,30.1,-88.1,%s,'Mobile',%s,'AL','AL')",
                [f"1_{slug}", f"1_{slug}", analysis, slug, kind, raw or street, f"{street}, {city}, AL", street,
                 f"{street}, {city}, AL", read_at, city])  # fmt: skip


@pytest.fixture
def db(url):
    conn = psycopg2.connect(url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SETUP)
    for slug, (street, said) in PLACES.items():
        full = f"{street}, Mobile, AL"
        cur.execute("INSERT INTO bronze.bronze_places_from_ai VALUES (1,%s,%s,'street_address',%s,%s,%s,'Mobile','AL',%s,now())",
                    [f"1_{slug}", slug, street, full, street, full])  # fmt: skip
        add_stored(cur, slug, street)
        cur.execute("INSERT INTO bronze.bronze_decisions_from_ai VALUES (1,%s,jsonb_build_array(%s::text),%s,'')",
                    [slug, slug, said])  # fmt: skip
        cur.execute("INSERT INTO gold.event_decision VALUES (%s,77,%s,jsonb_build_array('city_hall',%s::text),%s,'',now())",
                    [slug, slug, slug, said])  # fmt: skip
        cur.execute("INSERT INTO bronze.place_geocode_cache VALUES (lower(%s), %s)", [full, full])
    add_stored(cur, "home_3_ash_ct", "3 Ash Court", analysis=88)
    cur.execute("CREATE VIEW staging.stg_places__home_address AS "
                + render("models/staging/stg_places__home_address.sql"))  # fmt: skip
    yield cur
    conn.close()


UNDO = """
WITH s AS (SELECT DISTINCT analysis_id, home_id, place_id FROM bronze.place_home_address)
UPDATE gold.event_decision d SET
  primary_place_id = coalesce((SELECT s.place_id FROM s WHERE s.analysis_id = d.analysis_id AND s.home_id = d.primary_place_id),
                              d.primary_place_id),
  place_refs = coalesce((SELECT jsonb_agg(coalesce(s.place_id, r.ref) ORDER BY r.ord)
                         FROM jsonb_array_elements_text(CASE WHEN jsonb_typeof(d.place_refs) = 'array' THEN d.place_refs END)
                              WITH ORDINALITY AS r(ref, ord)
                         LEFT JOIN s ON s.analysis_id = d.analysis_id AND s.home_id = r.ref), d.place_refs)
WHERE d.primary_place_id ~ '^home_[0-9a-f]{12}$' OR d.place_refs::text ~ '"home_[0-9a-f]{12}"';
UPDATE gold.event_place p SET
  place_id = s.place_id, extraction_key = s.extraction_key, raw_text = s.raw_text,
  normalized_address = s.normalized_address, street_address = s.street_address, geocode_query = s.geocode_query,
  latitude = s.latitude, longitude = s.longitude
FROM bronze.place_home_address s
WHERE s.event_place_id = p.event_place_id AND s.extracted_at = p.extracted_at AND p.place_id = s.home_id
"""


def mask_places(cur):
    cur.execute(render("macros/mask_home_places.sql", "{{ mask_home_places() }}"))


def mask_refs(cur):
    cur.execute(render("macros/mask_home_places.sql", "{{ mask_home_decision_refs() }}"))


def rows(cur, sql, *args):
    cur.execute(sql, args)
    return cur.fetchall()


def test_a_numbered_address_is_a_home_unless_it_is_clearly_a_business(db):
    found = rows(db, "SELECT DISTINCT place_id FROM staging.stg_places__home_address WHERE is_home")
    # "Center" and "Park" are street names, not businesses; a home word beats a business word.
    assert {r[0] for r in found} == HOMES


@pytest.mark.parametrize(
    ("kind", "raw", "street", "city", "is_home"),
    [
        # the city's own name is not a business word
        ("street_address", "61 Birch Lane", "61 Birch Lane", "Asbury Park", True),
        ("street_address", "61 Birch Lane Cafe", "61 Birch Lane", "Asbury Park", False),
        # an ordinal street, a count, a block and a county road have no house number; None = not listed at all
        ("street_address", "10th Avenue", "10th Avenue", "Mobile", None),
        ("street_address", "212 10th Avenue", "212 10th Avenue", "Mobile", True),
        ("street_address", "100 block of Fern Street", "100 block of Fern Street", "Mobile", None),
        ("street_address", "200 North", "200 North", "Mobile", None),
        ("street_address", "12 and 14 Fern Street", "12 and 14 Fern Street", "Mobile", True),
        ("street_address", "W7123 Fern Road", "W7123 Fern Road", "Mobile", True),
        # the reading put only the road in street_address
        ("street_address", "2405 Fern Road 809", "Fern Road 809", "Mobile", True),
        # roads and junctions
        ("corridor", "County Road 101 Fern Road", "County Road 101 Fern Road", "Mobile", None),
        ("intersection", "Highway 31 onto 29th Avenue", "Highway 31 and 29th Avenue", "Mobile", None),
        ("bridge", "15th Street bridge", "15th Street", "Mobile", None),
        ("street", "7th", "7th Street", "Mobile", None),
        ("corridor", "Fern Street from 2901 Birch Avenue", "Fern Street", "Mobile", True),
        # a facility with its own name, and a public body's building
        ("facility", "Amos Fern Tower at 2 Birch Avenue", "2 Birch Avenue", "Mobile", False),
        ("facility", "2 Birch Avenue", "2 Birch Avenue", "Mobile", True),
        ("facility", "the barn at 2 Birch Avenue", "2 Birch Avenue", "Mobile", True),
        ("facility", "the Fern residence at 2 Birch Avenue", "2 Birch Avenue", "Mobile", True),
        ("street_address", "County Annex 2 Birch Avenue", "2 Birch Avenue", "Mobile", False),
    ],
)
def test_what_counts_as_a_house_number_and_a_public_place(db, kind, raw, street, city, is_home):
    add_stored(db, "case", street, kind=kind, raw=raw, city=city)
    found = rows(db, "SELECT is_home FROM staging.stg_places__home_address WHERE place_id = 'case'")
    assert found == ([] if is_home is None else [(is_home,)])


@pytest.mark.parametrize("word", ["church", "mosque", "synagogue", "temple", "gurdwara", "place of worship", "house of worship"])
def test_a_place_of_worship_is_a_public_place_for_every_faith(db, word):
    add_stored(db, "case", "2 Birch Avenue", raw=f"the {word} at 2 Birch Avenue")
    assert rows(db, "SELECT is_home FROM staging.stg_places__home_address WHERE place_id = 'case'") == [(False,)]


def test_one_run_blanks_home_rows_and_keeps_their_decisions_linked(db):
    mask_places(db)
    mask_refs(db)  # once: a second run would hide a column the first one missed
    blanked = rows(db, "SELECT * FROM gold.event_place WHERE street_address IS NULL")
    assert len(blanked) == len(HOMES)
    assert not any(w in str(blanked).lower() for w in ("oak", "center", "park", "elm", "ash", "30.1", "88.1"))
    decisions = rows(db, "SELECT primary_place_id, place_refs FROM gold.event_decision WHERE primary_place_id <> '500_main_st'")
    assert len(decisions) == 4
    assert all(refs == ["city_hall", primary] for primary, refs in decisions)
    assert rows(db, "SELECT count(*) FROM gold.event_decision d JOIN gold.event_place p ON p.analysis_id = d.analysis_id "
                    "AND p.place_id = d.primary_place_id") == [(5,)]  # fmt: skip
    assert rows(db, "SELECT street_address, latitude FROM gold.event_place WHERE place_id = '500_main_st'") == [("500 Main Street", 30.1)]
    assert rows(db, "SELECT count(*) FROM bronze.bronze_places_from_ai WHERE street_address IS NOT NULL") == [(5,)]


def test_every_blanked_row_can_be_put_back_from_its_copy(db):
    columns = "place_id, extraction_key, raw_text, normalized_address, street_address, geocode_query, latitude, longitude"
    everything = f"SELECT event_place_id, extracted_at, {columns} FROM gold.event_place ORDER BY 1, 2"
    refs = "SELECT event_decision_id, primary_place_id, place_refs FROM gold.event_decision ORDER BY 1"
    before, refs_before = rows(db, everything), rows(db, refs)
    mask_places(db)
    mask_refs(db)
    masked, refs_masked = rows(db, everything), rows(db, refs)
    mask_places(db)  # a rebuild runs it again: nothing new to copy or blank
    mask_refs(db)
    assert (rows(db, everything), rows(db, refs)) == (masked, refs_masked)
    assert rows(db, "SELECT count(*), count(street_address) FROM bronze.place_home_address") == [(5, 5)]

    for statement in UNDO.split(";"):  # the undo in pull_requests/pr-5561-review.md
        db.execute(statement)
    assert (rows(db, everything), rows(db, refs)) == (before, refs_before)
    mask_places(db)  # an identical copy already covers them, and gives the same ids
    mask_refs(db)
    assert (rows(db, everything), rows(db, refs)) == (masked, refs_masked)


def test_a_home_id_is_random_and_stays_the_same_when_the_place_is_read_again(db):
    mask_places(db)
    copies = rows(db, "SELECT home_id, place_id, extraction_key FROM bronze.place_home_address")
    for home_id, slug, key in copies:
        known = [slug, key, f"77_{slug}", f"77{slug}", slug.replace("_", " ")]
        assert home_id[5:] not in {hashlib.md5(k.encode()).hexdigest()[:12] for k in known}
    ids = {slug: home_id for home_id, slug, _ in copies}
    add_stored(db, "12_oak_st", "12 Oak Street", read_at="2026-12-20")
    mask_places(db)
    assert rows(db, "SELECT DISTINCT place_id FROM gold.event_place WHERE event_place_id = md5('1_12_oak_st')") == [(ids["12_oak_st"],)]
    assert rows(db, "SELECT count(*) FROM bronze.place_home_address") == [(6,)]


@pytest.mark.parametrize("problem", ["another copy", "wrong table"])
def test_without_a_copy_nothing_is_blanked_and_the_build_fails(db, problem):
    if problem == "another copy":  # the same row's copy holds something else, so it doesn't cover this row
        db.execute(render("macros/mask_home_places.sql", "{{ place_home_address_table() }}"))
        db.execute("INSERT INTO bronze.place_home_address (event_place_id, extracted_at, home_id, extraction_key, street_address) "
                   "VALUES (md5('1_12_oak_st'), %s, 'home_000000000000', '1_x', 'other')", [READ_AT])  # fmt: skip
    else:
        db.execute("CREATE TABLE bronze.place_home_address (event_place_id text)")
    before = rows(db, "SELECT * FROM gold.event_place ORDER BY 1")
    with pytest.raises(psycopg2.Error) as err:
        mask_places(db)
    assert "Home addresses were not copied, so none was blanked" in str(err.value)
    assert "oak" not in str(err.value).lower()
    assert rows(db, "SELECT * FROM gold.event_place ORDER BY 1") == before


def test_the_builds_copy_and_blank_by_themselves(db):
    hooks = (DBT / "models/marts/event_place.sql").read_text().split("post_hook=")[1].split("\n")[0]
    assert hooks.index("mask_home_places()") < hooks.index("mask_home_decision_refs()")
    macros = (DBT / "macros/mask_home_places.sql").read_text()
    assert macros.count("update gold.event_place") == 1  # the one statement that copies first
    # the nightly event_decision build may run before event_place was ever built with this
    before = rows(db, "SELECT * FROM gold.event_decision ORDER BY 1")
    mask_refs(db)
    assert rows(db, "SELECT * FROM gold.event_decision ORDER BY 1") == before


def fake_geocode(addresses):
    return [CensusGeocodeResult(a.record_id, "Ash" in a.street, 30.1, -88.1, a.street) for a in addresses]


def fake_groups(cur, points):
    return {k: "010970001002" for k in points}


@pytest.mark.parametrize("blanked_first", [False, True])
def test_the_job_stores_only_the_block_group_and_tract_and_removes_nothing(url, db, blanked_first):
    if blanked_first:  # a build before the lookup: the stored-only home's address is in the copy
        mask_places(db)
    assert home_tracts.run(url, geocode=fake_geocode, block_groups=fake_groups) == {"homes": 5, "with_tract": 1}
    found = rows(db, "SELECT count(*), count(tract_geoid), max(tract_geoid), max(block_group_geoid) FROM bronze.place_home_tract")
    assert found == [(5, 1, "01097000100", "010970001002")]
    assert rows(db, "SELECT count(*) FROM bronze.place_geocode_cache") == [(5,)]
    assert home_tracts.run(url, geocode=fake_geocode, block_groups=lambda cur, points: {})["homes"] == 0


def test_the_job_does_not_stop_the_night_when_the_homes_view_is_missing(url, db):
    db.execute("DROP VIEW staging.stg_places__home_address")
    assert home_tracts.run(url, geocode=fake_geocode, block_groups=fake_groups) == {"homes": 0, "with_tract": 0}
