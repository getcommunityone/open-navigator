"""A private home is shown by its census tract, never its block group, and no stored row changes (#5560).

Runs the real dbt SQL on a throwaway Postgres cluster made for this test (dbt_sql.py); it never touches a configured
database. Every address and name here is made up.
"""

import hashlib
import json

import dbt_sql
import psycopg2
import pytest
import yaml
from ingestion.geocode import home_tracts
from ingestion.geocode.census_batch import CensusGeocodeResult

pytestmark = pytest.mark.skipif(
    dbt_sql.BIN is None,
    reason="needs the Postgres server binaries for a throwaway cluster",
)

EVENT = "legacy_event_id int, c1_event_id varchar(50), state_code varchar(2), state text, jurisdiction_name varchar(200), jurisdiction_type varchar(50), city varchar(100)"
SETUP = f"""
CREATE SCHEMA bronze; CREATE SCHEMA gold; CREATE SCHEMA staging; CREATE EXTENSION pg_trgm;
CREATE TABLE bronze.place_geocode_cache (geocode_key text primary key, query_text text, latitude float8, longitude float8,
  geocode_source text, geocode_status text);
CREATE TABLE gold.event_place (event_place_id text, extraction_key text, analysis_id int, {EVENT}, place_id text, raw_text text,
  normalized_address text, place_type text, street_address text, place_city text, place_state_code text, geocode_query text,
  latitude float8, longitude float8, geocode_status text, linked_decision_ids jsonb, linked_item_ids jsonb, mention_count int,
  source_ai_model varchar(100), extracted_at timestamp, PRIMARY KEY (event_place_id, extracted_at));
CREATE TABLE gold.event_decision (event_decision_id text, extraction_key text, analysis_id int, {EVENT}, decision_id text,
  subject_id text, primary_place_id text, place_refs jsonb, legislation_refs jsonb, financial_item_refs jsonb, headline text,
  decision_statement text, primary_theme text, outcome text, vote_tally jsonb, human_element jsonb, competing_views jsonb,
  smart_brevity jsonb, source_ai_model varchar(100), extracted_at timestamp, search_tsv tsvector,
  PRIMARY KEY (event_decision_id, extracted_at));
CREATE TABLE gold.event_decision_place (event_decision_place_id text, event_decision_id text, place_id text, is_primary boolean);
CREATE TABLE gold.decision_place_label (event_decision_id text, state_code text, jurisdiction_id text, place_id text,
  place_type text, place_label text, agreement_basis text, latitude float8, longitude float8);
CREATE TABLE gold.item_interestingness (event_decision_id text, meeting_id int, jurisdiction_id text, jurisdiction_source text,
  jurisdiction_name text, state_code text, state text, city text, size_tier int, occurred_at date, scheduled_for date,
  subject_id text, subject_key text, title text, summary text, primary_theme text, cofog_code text, outcome text,
  conflict float8, money float8, novelty float8, engagement float8, surprise float8, urgency float8, buried float8,
  votes_yes int, votes_no int, total_votes int, competing_views_count int, has_competing_views boolean,
  public_comment_speaker_count int, net_dollar_impact numeric, appearance_idx int, is_reversal boolean, is_revisit boolean,
  primary_latitude float8, primary_longitude float8, time_decay float8, interestingness_score float8, top_signals jsonb);
CREATE TABLE bronze.bronze_census_block_2020 (block_geoid text primary key, state_fips text, county_fips text, place_fips text, cousub_fips text,
  population int, zcta text);
CREATE TABLE gold.jurisdictions (jurisdiction_id text, geoid text, jurisdiction_type text, name text, latitude numeric, longitude numeric,
  area_sq_miles numeric, population bigint, is_government boolean);
CREATE TABLE gold.census_block_group (geoid text primary key, state_code text, state text, latitude float8, longitude float8);
INSERT INTO gold.census_block_group VALUES ('010970001001','AL','Alabama',30.5,-88.3), ('010970001002','AL','Alabama',30.5,-88.5), ('010970099003','AL','Alabama',30.9,-88.9),
  ('130970125021','GA','Georgia',33.5,-84.5);
"""
# The few PostGIS functions the model calls, for a server without PostGIS (CI): an area is a box. The homes' tract is two block
# groups side by side, and its newest shapes count. One test below uses the real functions.
BOXES = """
CREATE FUNCTION st_makepoint(float8, float8) RETURNS point LANGUAGE sql AS 'SELECT point($1, $2)';
CREATE FUNCTION st_setsrid(point, int) RETURNS point LANGUAGE sql AS 'SELECT $1';
CREATE FUNCTION st_contains(box, point) RETURNS boolean LANGUAGE sql AS 'SELECT $2 <@ $1';
CREATE FUNCTION st_pointonsurface(box) RETURNS point LANGUAGE sql AS 'SELECT center($1)';
CREATE FUNCTION st_x(point) RETURNS float8 LANGUAGE sql AS 'SELECT ($1)[0]';
CREATE FUNCTION st_y(point) RETURNS float8 LANGUAGE sql AS 'SELECT ($1)[1]';
CREATE AGGREGATE st_union(box) (SFUNC = bound_box, STYPE = box);
CREATE TABLE bronze.bronze_census_block_group (geoid text, vintage int, state_code text, geom box);
INSERT INTO bronze.bronze_census_block_group VALUES
  ('010970001001', 2025, 'AL', box(point(-88.375, 30.375), point(-88.25, 30.625))),
  ('010970001002', 2025, 'AL', box(point(-88.625, 30.375), point(-88.375, 30.625))),
  ('010970001002', 2020, 'AL', box(point(-80, 20), point(-79, 21))),
  ('010970099003', 2025, 'AL', box(point(-88.95, 30.85), point(-88.85, 30.95))),
  ('130970125021', 2025, 'GA', box(point(-84.6, 33.4), point(-84.4, 33.6)));
"""
PLACES = {  # slug: (street address, what the decision about it says)
    "12_oak_st": ("12 Oak Street", "Variance for a porch at 12 Oak Street"),
    "40_center_st": (
        "40 Center Street",
        "Public hearing on a setback at 40 Center Street",
    ),
    "9_park_ave": ("9 Park Avenue", "Setback"),
    "500_main_st": (
        "500 Main Street",
        "Approve a hotel development at 500 Main Street",
    ),
    "7_elm_rd": (
        "7 Elm Road",
        "Liquor license for the home of a resident at 7 Elm Road",
    ),
}
HOMES = {*PLACES} - {"500_main_st"}
READ_AT = "2026-12-01"
POINT = (30.123456, -88.123456)  # every home's own point: never served
PUBLIC_POINT = (30.654321, -88.654321)
PUBLIC = {"500_main_st", "city_hall", "the_square"}
TABLES = (
    "event_place_geocoded",
    "event_decision",
    "event_decision_place",
    "event_decision_home",
    "decision_place_label",
    "item_interestingness",
)
GROUP = "010970001002"  # the block group found for every home: kept in the private tables, never served
TRACT = GROUP[:11]
AREA = "Census tract 1"
TRACT_POINT = (30.5, -88.4375)  # inside the tract, and not its block group's own point


@pytest.fixture(scope="module")
def cluster():
    with dbt_sql.server() as url:
        yield url


@pytest.fixture
def url(cluster):
    return dbt_sql.new_database(cluster)


def point_of(slug):
    return PUBLIC_POINT if slug in PUBLIC else POINT


def add_place(
    cur,
    slug,
    street,
    *,
    kind="street_address",
    raw=None,
    city="Mobile",
    state="AL",
    read_at=READ_AT,
    analysis=77,
    event=1,
):
    full = f"{street}, {city}, {state}"
    cur.execute(
        "INSERT INTO gold.event_place (event_place_id, extraction_key, analysis_id, state_code, city, place_id, raw_text, "
        "normalized_address, place_type, street_address, place_city, place_state_code, geocode_query, latitude, longitude, extracted_at) "
        "VALUES (md5(%s), %s, %s, 'AL', 'Mobile', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        [
            f"{event}_{slug}",
            f"{event}_{slug}",
            analysis,
            slug,
            raw or street,
            full,
            kind,
            street,
            city,
            state,
            full,
            *point_of(slug),
            read_at,
        ],
    )


def add_decision(
    cur,
    key,
    said,
    primary,
    refs=(),
    *,
    analysis=77,
    subject=None,
    laws=(),
    statement="",
):
    cur.execute(
        "INSERT INTO gold.event_decision (event_decision_id, extraction_key, analysis_id, state_code, subject_id, primary_place_id, place_refs, "
        "legislation_refs, financial_item_refs, headline, decision_statement, extracted_at) VALUES (%s,%s,%s,'AL',%s,%s,%s,%s,'[]',%s,%s,%s)",
        [
            key,
            f"k_{key}",
            analysis,
            subject,
            primary,
            json.dumps(list(refs)),
            json.dumps(list(laws)),
            said,
            statement,
            READ_AT,
        ],
    )
    for slug in {*refs, *([primary] if primary else [])}:
        cur.execute(
            "INSERT INTO gold.event_decision_place VALUES (md5(%s||'|'||%s), %s, %s, %s)",
            [key, slug, key, slug, slug == primary],
        )


@pytest.fixture
def db(url):
    yield from filled(url, BOXES)


@pytest.fixture
def db_without_shapes(url):
    yield from filled(url, "")


def filled(url, shapes):
    conn = psycopg2.connect(url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SETUP + shapes)
    for i, (slug, (street, said)) in enumerate(PLACES.items()):
        add_place(cur, slug, street)
        add_decision(
            cur,
            f"d{i}",
            said,
            slug,
            ["city_hall", slug],
            subject=f"rezoning_{slug}",
            laws=[f"variance_{slug}", "ordinance_2026_12"],
        )
        cur.execute(
            "INSERT INTO gold.decision_place_label VALUES (%s,'AL','mobile',%s,'street_address',%s,'place_city',%s,%s)",
            [f"d{i}", slug, f"{street}, Mobile, AL", *point_of(slug)],
        )
        cur.execute("INSERT INTO gold.item_interestingness (event_decision_id, state_code, subject_id, subject_key, title, primary_latitude, primary_longitude) "
                    "VALUES (%s,'AL',%s,%s,%s,%s,%s)", [f"d{i}", f"rezoning_{slug}", f"rezoning {slug.replace('_', ' ')}", said, *point_of(slug)])  # fmt: skip
    add_place(cur, "city_hall", "", kind="facility", raw="City Hall")
    cur.execute(
        "CREATE TABLE bronze.place_home_tract (event_place_id text primary key, tract_geoid text, looked_up_at timestamptz default now(), block_group_geoid text, block_geoid text)"
    )
    cur.execute(
        "INSERT INTO bronze.place_home_tract SELECT event_place_id, left(%s, 11), now(), %s FROM gold.event_place WHERE place_id = ANY(%s)",
        [GROUP, GROUP, list(HOMES)],
    )
    yield cur
    conn.close()


def rows(cur, sql, *args):
    cur.execute(sql, args or None)
    return cur.fetchall()


def build(cur, mode="view", **variables):
    dbt = dbt_sql.DbtSql(cur)
    for model in (
        "event_place_geocoded",
        "stg_places__home_address",
        "int_census__home_area",
        "event_place_home",
        "event_decision_home",
    ):
        dbt.build(model)
    dbt.publish(public_serving_mode=mode, **variables)
    return dbt


def verdict(cur, slug="case"):
    dbt_sql.DbtSql(cur).build("stg_places__home_address")
    return rows(
        cur,
        "SELECT is_home FROM staging.stg_places__home_address WHERE place_id = %s",
        slug,
    )


# ---- which places are homes ----


def test_a_numbered_address_is_a_home_unless_it_is_clearly_a_business(db):
    verdict(db)
    found = rows(
        db, "SELECT place_id FROM staging.stg_places__home_address WHERE is_home"
    )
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
        (
            "street_address",
            "100 block of Fern Street",
            "100 block of Fern Street",
            "Mobile",
            None,
        ),
        ("street_address", "200 North", "200 North", "Mobile", None),
        (
            "street_address",
            "12 and 14 Fern Street",
            "12 and 14 Fern Street",
            "Mobile",
            True,
        ),
        ("street_address", "W7123 Fern Road", "W7123 Fern Road", "Mobile", True),
        # the reading put only the road in street_address
        ("street_address", "2405 Fern Road 809", "Fern Road 809", "Mobile", True),
        # roads and junctions
        (
            "corridor",
            "County Road 101 Fern Road",
            "County Road 101 Fern Road",
            "Mobile",
            None,
        ),
        (
            "intersection",
            "Highway 31 onto 29th Avenue",
            "Highway 31 and 29th Avenue",
            "Mobile",
            None,
        ),
        ("bridge", "15th Street bridge", "15th Street", "Mobile", None),
        ("street", "7th", "7th Street", "Mobile", None),
        (
            "corridor",
            "Fern Street from 2901 Birch Avenue",
            "Fern Street",
            "Mobile",
            True,
        ),
        # a facility with its own name, and a public body's building
        (
            "facility",
            "Amos Fern Tower at 2 Birch Avenue",
            "2 Birch Avenue",
            "Mobile",
            False,
        ),
        ("facility", "2 Birch Avenue", "2 Birch Avenue", "Mobile", True),
        ("facility", "the barn at 2 Birch Avenue", "2 Birch Avenue", "Mobile", True),
        (
            "facility",
            "the Fern residence at 2 Birch Avenue",
            "2 Birch Avenue",
            "Mobile",
            True,
        ),
        (
            "street_address",
            "County Annex 2 Birch Avenue",
            "2 Birch Avenue",
            "Mobile",
            False,
        ),
        # a street said without its "Street" is still a street, whatever its name
        ("street_address", "12 Fern Park", "12 Fern Park", "Mobile", True),
        ("street_address", "450 South College", "450 South College", "Mobile", True),
        ("street_address", "30 Church", "30 Church", "Mobile", True),
        ("street_address", "30 Temple", "30 Temple", "Mobile", True),
        ("street_address", "12 Fern Water Company", "12 Fern", "Mobile", False),
        ("park", "12 Fern Park", "12 Fern Park", "Mobile", False),
    ],
)
def test_what_counts_as_a_house_number_and_a_public_place(
    db, kind, raw, street, city, is_home
):
    add_place(db, "case", street, kind=kind, raw=raw, city=city)
    assert verdict(db) == ([] if is_home is None else [(is_home,)])


@pytest.mark.parametrize(
    "word",
    [
        "church",
        "mosque",
        "synagogue",
        "temple",
        "gurdwara",
        "place of worship",
        "house of worship",
    ],
)
def test_a_place_of_worship_is_a_public_place_for_every_faith(db, word):
    add_place(db, "case", "2 Birch Avenue", raw=f"the {word} at 2 Birch Avenue")
    assert verdict(db) == [(False,)]


@pytest.mark.parametrize(
    ("primary", "said", "is_home"),
    [
        (
            "500_main_st",
            "Approve the hotel at 500 Main Street",
            True,
        ),  # a neighbour who spoke about the hotel
        (
            "500_main_st",
            "Approve the hotel at 2 Birch Avenue",
            False,
        ),  # the text gives this address
        ("case", "Approve the hotel", False),  # it is the decision's main place
        (
            "case",
            "Short-term rental at 2 Birch Avenue run by Fern Company",
            True,
        ),  # a house that is rented
    ],
)
def test_a_decisions_words_count_only_when_it_is_about_that_address(
    db, primary, said, is_home
):
    add_place(db, "case", "2 Birch Avenue")
    add_decision(db, "hotel", said, primary, ["500_main_st", "case"])
    assert verdict(db) == [(is_home,)]


# ---- what the site reads ----


def stored(cur):
    names = [
        r[0]
        for r in rows(
            cur,
            "SELECT schemaname||'.'||tablename FROM pg_tables WHERE schemaname IN ('gold','bronze') ORDER BY 1",
        )
    ]
    return {
        n: sorted(str(r[0]) for r in rows(cur, f"SELECT t::text FROM {n} t"))
        for n in names
    }


@pytest.mark.parametrize("mode", ["view", "materialize"])
def test_no_stored_row_changes_and_nothing_served_holds_a_homes_address(db, mode):
    before = stored(db)
    build(db, mode)
    after = stored(db)
    assert {
        n: after[n] for n in before
    } == before  # every row of every table that was there, compared whole
    assert set(after) - set(before) == {
        "bronze.place_home_id",
        "bronze.bronze_census_block_outline_2020",  # empty until ingestion.census.block_streets has run (#5636)
        "bronze.bronze_census_block_street_2020",
        "bronze.bronze_census_tract_road_2020",
        "gold.int_census__home_area",
        "gold.event_place_home",
        "gold.event_decision_home",
        "gold.event_place_geocoded",  # indexed table rebuilt nightly (#5986)
    }

    kinds = {
        r[0]
        for r in rows(
            db,
            "SELECT table_type FROM information_schema.tables WHERE table_schema='public' AND table_name = ANY(%s)",
            list(TABLES),
        )
    }
    assert kinds == {"VIEW" if mode == "view" else "BASE TABLE"}
    for table in TABLES:
        # headline, statement and title are masked when they are answered (tests/test_privacy_redaction_api.py)
        served = rows(
            db,
            f"SELECT (to_jsonb(t) - '{{headline,decision_statement,title}}'::text[])::text FROM public.{table} t",
        )
        assert served, table
        text = " ".join(r[0] for r in served).lower()
        for slug, (street, _) in PLACES.items():
            if slug in HOMES:
                number, word = street.lower().split()[:2]
                assert not any(
                    x in text
                    for x in (
                        slug,
                        street.lower(),
                        f"{number} {word}",
                        f"{number}_{word}",
                    )
                ), table
        assert str(POINT[0]) not in text and str(POINT[1]) not in text, table
        assert GROUP not in text and "block_group" not in text, table  # the tract, never the block group
    assert rows(db, "SELECT count(*) FROM gold.event_place_home WHERE block_group_geoid = %s", GROUP) == [(len(HOMES),)]
    assert rows(
        db,
        "SELECT to_regclass('public.event_place_home'), to_regclass('public.event_place')",
    ) == [(None, None)]


@pytest.mark.parametrize("mode", ["view", "materialize"])
def test_a_home_is_served_as_its_area_and_a_public_place_as_before(db, mode):
    build(db, mode)
    home = "SELECT place_id, raw_text, normalized_address, street_address, geocode_query, latitude, longitude, geocode_source, location_is_approximate, tract_geoid, area_name FROM public.event_place_geocoded"
    served = rows(db, f"{home} WHERE location_is_approximate")
    assert len(served) == len(HOMES)
    assert {r[1:] for r in served} == {
        (None, None, None, None, *TRACT_POINT, "census_tract", True, TRACT, AREA)
    }
    public = rows(db, f"{home} WHERE place_id = '500_main_st'")
    assert public == [
        (
            "500_main_st",
            "500 Main Street",
            "500 Main Street, Mobile, AL",
            "500 Main Street",
            "500 Main Street, Mobile, AL",
            *PUBLIC_POINT,
            "extract",
            False,
            None,
            None,
        )
    ]
    labels = rows(
        db,
        "SELECT event_decision_id, place_label, latitude, location_is_approximate FROM public.decision_place_label ORDER BY 1",
    )
    assert labels == [
        (f"d{i}", "500 Main Street, Mobile, AL", PUBLIC_POINT[0], False)
        if i == 3
        else (
            f"d{i}",
            # "a home" only where the decision says porch or home
            f"{'A home' if i in (0, 4) else 'An address'} in {AREA}",
            TRACT_POINT[0],
            True,
        )
        for i in range(5)
    ]


def test_the_decision_its_place_and_its_label_carry_the_same_random_id(db):
    build(db)
    joined = rows(
        db,
        """SELECT count(*) FROM public.event_decision d JOIN public.event_decision_place p USING (event_decision_id)
      JOIN public.event_place_geocoded g ON g.analysis_id = d.analysis_id AND g.place_id = p.place_id
      JOIN public.decision_place_label l USING (event_decision_id) WHERE p.is_primary AND d.primary_place_id = p.place_id AND l.place_id = p.place_id""",
    )
    assert joined == [(5,)]
    served = rows(
        db,
        "SELECT event_decision_id, subject_id, primary_place_id, place_refs, legislation_refs FROM public.event_decision ORDER BY 1",
    )
    for key, subject, primary, refs, laws in served:
        assert refs == ["city_hall", primary]
        if key == "d3":
            assert (subject, primary, laws) == (
                "rezoning_500_main_st",
                "500_main_st",
                ["variance_500_main_st", "ordinance_2026_12"],
            )
        else:
            assert (
                primary.startswith("place_home_")
                and subject == primary
                and laws == ["ordinance_2026_12"]
            )
    keys = rows(
        db,
        "SELECT i.subject_key FROM public.item_interestingness i JOIN public.event_decision d USING (event_decision_id) WHERE i.subject_key = d.subject_id",
    )
    assert len(keys) == len(HOMES)  # money_flow.py still groups a home's items together


@pytest.mark.parametrize(
    ("street", "written"),
    [
        ("12 Stony Brook", "12_stonybrook"),  # one word in the id, two in the address
        ("12 to 14 East Fern", "12_to_14_east_fern"),
        ("12 Fern Street", "12a_n_fern_st"),
    ],
)
def test_an_id_that_spells_a_homes_address_another_way_is_not_served(
    db, street, written
):
    add_place(db, "case", street)
    add_decision(
        db,
        "case",
        f"Variance at {street}",
        "case",
        ["case"],
        subject=f"variance_{written}_mobile",
        laws=[f"variance_{written}", "ordinance_2026_12"],
    )
    build(db)
    [(subject, primary, laws)] = rows(
        db,
        "SELECT subject_id, primary_place_id, legislation_refs FROM public.event_decision WHERE event_decision_id='case'",
    )
    assert subject == primary and primary.startswith("place_home_")
    assert laws == ["ordinance_2026_12"]


def test_an_id_is_random_has_no_digits_and_stays_the_same(db):
    build(db)
    ids = dict(
        rows(db, "SELECT place_id, home_id FROM gold.event_place_home WHERE is_home")
    )
    assert set(ids) == HOMES and len(set(ids.values())) == len(HOMES)
    for slug, home_id in ids.items():
        assert not any(c.isdigit() for c in home_id)
        for known in (
            slug,
            f"1_{slug}",
            f"mobile, AL|{slug}",
            PLACES[slug][0],
            f"{PLACES[slug][0]}, Mobile, AL",
        ):
            for digest in (hashlib.md5, hashlib.sha1, hashlib.sha256):
                found = (
                    digest(known.encode())
                    .hexdigest()[:16]
                    .translate(str.maketrans("0123456789", "ghijklmnop"))
                )
                assert home_id != f"place_home_{found}"
    # a second build and the same address read in another meeting of that city: one id, and only new rows
    kept = rows(db, "SELECT * FROM bronze.place_home_id ORDER BY 2")
    add_place(db, "12_oak_st", "12 Oak Street", analysis=88, event=2)
    add_place(db, "12_oak_st", "12 Oak Street", analysis=89, event=3, city="Daphne")
    build(db)
    assert [
        r
        for r in rows(db, "SELECT * FROM bronze.place_home_id ORDER BY 2")
        if r in kept
    ] == kept
    again = dict(
        rows(
            db,
            "SELECT analysis_id, home_id FROM gold.event_place_home WHERE place_id = '12_oak_st'",
        )
    )
    assert again[77] == again[88] == ids["12_oak_st"] != again[89]


def test_a_numbered_address_nobody_has_checked_is_not_served(db):
    dbt = build(db)
    add_place(db, "80_new_rd", "80 New Road")
    add_place(db, "the_square", "", kind="facility", raw="the square")
    db.execute(
        "UPDATE gold.event_place SET normalized_address='The Square', geocode_query='The Square' WHERE place_id='the_square'"
    )
    add_decision(
        db,
        "new",
        "Approve",
        "80_new_rd",
        ["80_new_rd", "the_square"],
        subject="rezoning_80_new_rd",
        laws=["variance_80_new_rd"],
    )
    dbt.build("event_place_geocoded")
    assert rows(
        db,
        "SELECT place_id FROM public.event_place_geocoded WHERE place_id IN ('80_new_rd','the_square')",
    ) == [("the_square",)]
    assert rows(
        db,
        "SELECT subject_id, primary_place_id, place_refs, legislation_refs FROM public.event_decision WHERE event_decision_id='new'",
    ) == [(None,) * 4]
    assert rows(
        db,
        "SELECT place_id FROM public.event_decision_place WHERE event_decision_id='new'",
    ) == [("the_square",)]


def test_an_answer_counts_only_for_the_text_it_was_made_for(db):
    """A meeting read again between two builds keeps its ids, so last night's "a public place" must not cover the new text."""
    dbt = build(db)
    slug, key = next(
        (slug, f"d{i}") for i, slug in enumerate(PLACES) if slug not in HOMES
    )
    served = "SELECT count(*) FROM public.event_place_geocoded WHERE place_id = %s"
    subject = (
        "SELECT subject_id FROM public.event_decision WHERE event_decision_id = %s"
    )
    assert rows(db, served, slug) == [(1,)]
    assert rows(db, subject, key) == [(f"rezoning_{slug}",)]
    db.execute(
        "UPDATE gold.event_place SET extracted_at = extracted_at + interval '1 day'"
    )
    db.execute(
        "UPDATE gold.event_decision SET extracted_at = extracted_at + interval '1 day'"
    )
    dbt.build("event_place_geocoded")
    assert rows(db, served, slug) == [(0,)]
    assert rows(db, subject, key) == [(None,)]
    build(db)
    assert rows(db, served, slug) == [(1,)]


def test_the_id_of_a_decisions_place_is_not_a_hash_of_a_homes_address(db):
    """md5(decision | address) can be checked against a list of known addresses, so a home's is made from its random id."""
    build(db)
    guess = (
        "SELECT count(*) FROM {}.event_decision_place AS p, unnest(%s::text[]) AS slug "
        "WHERE p.event_decision_place_id = md5(p.event_decision_id || '|' || slug)"
    )
    assert rows(db, guess.format("gold"), list(HOMES))[0][0] > 0
    assert rows(db, guess.format("public"), list(HOMES)) == [(0,)]


@pytest.mark.parametrize("mode", ["view", "materialize"])
def test_before_the_tables_exist_every_numbered_address_is_hidden(db, mode):
    dbt = dbt_sql.DbtSql(db)
    dbt.build("event_place_geocoded")
    dbt.publish(public_serving_mode=mode)
    assert rows(db, "SELECT place_id FROM public.event_place_geocoded") == [
        ("city_hall",)
    ]
    assert rows(
        db,
        "SELECT count(*), count(primary_place_id), count(subject_id) FROM public.event_decision",
    ) == [(5, 0, 0)]
    assert rows(db, "SELECT count(*) FROM public.decision_place_label") == [(0,)]


@pytest.mark.parametrize("mode", ["view", "materialize"])
def test_the_contracts_list_the_columns_each_public_relation_has(db, mode):
    build(db, mode)
    for table in TABLES:
        contract = yaml.safe_load(
            (dbt_sql.DBT / "contracts" / f"{table}.odcs.yaml").read_text()
        )
        found = rows(
            db,
            "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name=%s ORDER BY ordinal_position",
            table,
        )
        assert [c["name"] for c in contract["schema"][0]["properties"]] == [
            r[0] for r in found
        ], table


# ---- the area ----


@pytest.mark.parametrize(
    ("state", "group", "area"),
    [
        ("AL", GROUP, AREA),
        ("Alabama", GROUP, AREA),  # the reading sometimes writes the state in full
        ("AL", "130970125021", None),  # the address matched a street in Georgia
        ("GA", GROUP, None),
        ("GA", "130970125021", "Census tract 125.02"),
    ],
)
def test_an_area_counts_only_in_the_places_own_state(db, state, group, area):
    add_place(db, "3_fir_ct", "3 Fir Court", state=state)
    add_decision(db, "fir", "Variance at 3 Fir Court", "3_fir_ct", ["3_fir_ct"])
    db.execute(
        "INSERT INTO gold.decision_place_label VALUES ('fir','AL','mobile','3_fir_ct','street_address','3 Fir Court','place_city',%s,%s)",
        POINT,
    )
    db.execute(
        "INSERT INTO bronze.place_home_tract SELECT event_place_id, left(%s, 11), now(), %s FROM gold.event_place WHERE place_id='3_fir_ct'",
        [group, group],
    )
    build(db)
    assert rows(
        db,
        "SELECT is_home, area_name, latitude IS NOT NULL FROM gold.event_place_home WHERE place_id='3_fir_ct'",
    ) == [(True, area, area is not None)]
    served = rows(
        db,
        "SELECT g.area_name FROM public.event_place_geocoded g JOIN public.event_decision d ON d.primary_place_id = g.place_id AND d.analysis_id = g.analysis_id WHERE d.event_decision_id='fir'",
    )
    assert served == ([(area,)] if area else [])  # no area, no pin
    assert rows(
        db,
        "SELECT area_name FROM public.event_decision_home WHERE event_decision_id='fir'",
    ) == [(area,)]  # without one it is still an address that may be a home
    assert rows(
        db,
        "SELECT place_label, latitude IS NOT NULL FROM public.decision_place_label WHERE event_decision_id='fir'",
    ) == [(f"An address in {area}" if area else "An address (not shown)", area is not None)]


def test_two_block_groups_of_one_tract_are_one_area_and_one_pin(db):
    """The homes on 9 Park Avenue and 12 Oak Street are in two block groups of tract 1."""
    db.execute(
        "UPDATE bronze.place_home_tract SET block_group_geoid = '010970001001' WHERE event_place_id = md5('1_9_park_ave')"
    )
    add_decision(
        db,
        "both",
        "Variances at 12 Oak Street and 9 Park Avenue",
        "12_oak_st",
        ["12_oak_st", "9_park_ave"],
    )
    build(db)
    assert rows(
        db,
        "SELECT count(DISTINCT block_group_geoid), count(DISTINCT tract_geoid), count(DISTINCT (latitude, longitude)) FROM gold.event_place_home WHERE is_home",
    ) == [(2, 1, 1)]
    assert rows(
        db,
        "SELECT tract_geoid, area_name FROM public.event_decision_home WHERE event_decision_id = 'both'",
    ) == [(TRACT, AREA)]


def test_a_decision_about_homes_in_two_tracts_names_no_area(db):
    db.execute(
        "UPDATE bronze.place_home_tract SET tract_geoid = '01097009900', block_group_geoid = '010970099003' WHERE event_place_id = md5('1_9_park_ave')"
    )
    add_decision(
        db,
        "apart",
        "Variances at 12 Oak Street and 9 Park Avenue",
        "12_oak_st",
        ["12_oak_st", "9_park_ave"],
    )
    build(db)
    assert rows(
        db,
        "SELECT DISTINCT area_name FROM gold.event_place_home WHERE place_id IN ('12_oak_st', '9_park_ave') ORDER BY 1",
    ) == [(AREA,), ("Census tract 99",)]
    assert rows(
        db,
        "SELECT tract_geoid, area_name FROM public.event_decision_home WHERE event_decision_id = 'apart'",
    ) == [(None, None)]  # still "a home", with no area


def test_without_the_census_shapes_no_home_has_a_pin(db_without_shapes):
    db = db_without_shapes
    build(db)
    assert rows(
        db, "SELECT count(latitude) FROM gold.event_place_home WHERE is_home"
    ) == [(0,)]
    assert rows(
        db,
        "SELECT place_id FROM public.event_place_geocoded ORDER BY 1",
    ) == [("500_main_st",), ("city_hall",)]


def test_a_point_we_had_gives_its_own_tract_and_the_pin_is_inside_it(db_without_shapes):
    """On real PostGIS. The tract is three block groups in a C, so the middle of its outline is outside it."""
    db = db_without_shapes
    if not rows(db, "SELECT 1 FROM pg_available_extensions WHERE name = 'postgis'"):
        pytest.skip("needs PostGIS")
    db.execute("""CREATE EXTENSION postgis;
      CREATE TABLE bronze.bronze_census_block_group (geoid text, vintage int, state_code text, geom geometry(Geometry, 4326));
      INSERT INTO bronze.bronze_census_block_group VALUES
        ('010970099001', 2025, 'AL', st_setsrid(st_makeenvelope(-88.95, 30.85, -88.05, 30.95), 4326)),
        ('010970099002', 2025, 'AL', st_setsrid(st_makeenvelope(-88.95, 30.15, -88.85, 30.85), 4326)),
        ('010970099003', 2025, 'AL', st_setsrid(st_makeenvelope(-88.95, 30.05, -88.05, 30.15), 4326))""")
    add_place(db, "3_fir_ct", "3 Fir Court")  # never looked up
    build(db)
    [(area, inside, own, group)] = rows(
        db,
        """SELECT h.area_name, (SELECT st_contains(st_union(b.geom), st_setsrid(st_makepoint(h.longitude, h.latitude), 4326))
          FROM bronze.bronze_census_block_group b WHERE left(b.geoid, 11) = h.tract_geoid),
        h.latitude = p.latitude, h.block_group_geoid FROM gold.event_place_home h JOIN gold.event_place p USING (event_place_id)
        WHERE h.place_id = '3_fir_ct'""",
    )
    assert (area, inside, own, group) == ("Census tract 99", True, False, "010970099003")


def test_the_places_a_meeting_names_give_a_homes_tract_and_no_block_group(db):
    db.execute("""CREATE TABLE gold.event_documents (video_id text, state_code text, state text, jurisdiction_name text, event_title text,
        video_url text, event_date date, document_type text);
      CREATE TABLE gold.meeting_openpublica (meeting_id text, meeting_date_source text, meeting_date_confidence text);
      CREATE TABLE gold.meeting_video_kind (video_id text, is_public_meeting boolean);
      ALTER TABLE bronze.place_geocode_cache ADD COLUMN block_geoid text;
      CREATE TABLE bronze.bronze_meeting_place (meeting_key text, place_norm text, place_name text, place_type text, is_private_home boolean,
        tract_geoid text, block_group_geoid text, item_label text, event_decision_id text, quote text, start_seconds int, geocode_query text, is_current boolean);
      INSERT INTO gold.event_documents VALUES ('v1', 'AL', 'Alabama', 'Mobile', 'Council', 'https://example.org/v1', '2026-12-01', 'transcript');
      INSERT INTO bronze.place_geocode_cache (geocode_key, latitude, longitude, geocode_status) VALUES ('example hall, mobile, al', 30.5, -88.5, 'ok')""")
    db.execute(
        """INSERT INTO bronze.bronze_meeting_place VALUES
      ('v1', 'home:3', NULL, 'address', true, %s, %s, 'a variance', NULL, NULL, NULL, NULL, true),
      ('v1', 'example hall', 'Example Hall', 'facility', false, NULL, NULL, 'a lease', NULL, NULL, NULL, 'Example Hall, Mobile, AL', true)""",
        [TRACT, GROUP],
    )
    dbt_sql.DbtSql(db).build("meeting_place_tract")
    assert rows(
        db,
        "SELECT is_private_home, tract_geoid, block_group_geoid FROM gold.meeting_place_tract ORDER BY 1",
    ) == [(False, TRACT, GROUP), (True, TRACT, None)]


@pytest.mark.parametrize(
    ("said", "refs", "answer"),
    [
        ("Variance at 12 Oak Street", ["12_oak_st"], [(AREA,)]),
        (
            "Variance at 12 Oak Street and 40 Center Street",
            ["12_oak_st", "40_center_st"],
            [(AREA,)],
        ),  # both in one area
        (
            "Variance at 12 Oak Street",
            ["12_oak_st", "40_center_st"],
            [(AREA,)],
        ),  # the other home is not in the text
        (
            "Variance at 12 Oak Street and 500 Main Street",
            ["12_oak_st", "500_main_st"],
            [],
        ),  # which one is it?
        (
            "Variance at 12 Oak Street and 3 Fir Court",
            ["12_oak_st", "3_fir_ct"],
            [(None,)],
        ),  # both are homes, and one has no known area
        ("Variance", ["12_oak_st"], []),
        ("Variance at 500 Main Street", ["500_main_st"], []),
    ],
)
def test_the_words_say_home_and_area_only_when_true_of_every_address_in_the_text(
    db, said, refs, answer
):
    add_place(db, "3_fir_ct", "3 Fir Court")
    add_decision(db, "case", said, None, refs)
    build(db)
    assert rows(
        db,
        "SELECT area_name FROM public.event_decision_home WHERE event_decision_id = 'case'",
    ) == answer


# ---- the lookup ----


def fake_geocode(addresses):
    return [
        CensusGeocodeResult(a.record_id, "Oak" in a.street, *POINT, a.street)
        for a in addresses
    ]


def fake_groups(cur, points):
    return {k: GROUP for k in points}


def test_the_job_adds_the_block_group_and_tract_and_changes_no_row(url, db):
    assert verdict(db, "12_oak_st") == [(True,)]
    db.execute("ALTER TABLE bronze.place_home_tract RENAME TO before_this")
    before = stored(db)
    assert home_tracts.run(url, geocode=fake_geocode, block_groups=fake_groups) == {
        "homes": 4,
        "with_tract": 1,
        "with_block": 0,
    }
    found = rows(
        db,
        "SELECT count(*), count(tract_geoid), max(tract_geoid), max(block_group_geoid) FROM bronze.place_home_tract",
    )
    assert found == [(4, 1, GROUP[:11], GROUP)]
    looked_up = stored(db)
    assert {n: looked_up[n] for n in before} == before
    add_place(db, "14_oak_st", "14 Oak Street")
    assert (
        home_tracts.run(url, geocode=fake_geocode, block_groups=fake_groups)["homes"]
        == 1
    )  # only the new one
    assert set(looked_up["bronze.place_home_tract"]) < set(
        stored(db)["bronze.place_home_tract"]
    )


def test_the_job_does_not_stop_the_night_when_the_homes_view_is_missing(url, db):
    assert home_tracts.run(url, geocode=fake_geocode, block_groups=fake_groups) == {
        "homes": 0,
        "with_tract": 0,
        "with_block": 0,
    }


def never_asked(addresses):
    raise AssertionError("an address was sent")


def test_no_address_is_sent_when_the_shapes_are_missing(url, db_without_shapes):
    dbt_sql.DbtSql(db_without_shapes).build("stg_places__home_address")
    assert home_tracts.run(url, geocode=never_asked)["homes"] == 0


def test_an_address_with_no_answer_is_asked_about_again(url, db):
    """The service can send a cut-off file: an address it didn't name isn't saved as one with no tract."""
    verdict(db)
    db.execute("ALTER TABLE bronze.place_home_tract RENAME TO before_this")
    most = home_tracts.run(url, geocode=lambda a: fake_geocode(a)[:3], block_groups=fake_groups)
    assert most["homes"] == 3
    assert home_tracts.run(url, geocode=lambda a: [], block_groups=fake_groups)["homes"] == 0
    assert rows(db, "SELECT count(*) FROM bronze.place_home_tract") == [(3,)]
    assert home_tracts.run(url, geocode=fake_geocode, block_groups=fake_groups)["homes"] == 1


# ---- one answer for one address, and what we call it ----


def test_one_address_has_one_answer_in_every_meeting(db):
    """One meeting names the store, the next only the address: it is a business in both. A word for a home still wins."""
    add_place(db, "2_birch_ave", "2 Birch Avenue", raw="Fern Liquor Store, 2 Birch Avenue")
    add_place(db, "2_birch_ave", "2 Birch Avenue", analysis=78, event=2)
    add_place(db, "4_birch_ave", "4 Birch Avenue", raw="Fern Liquor Store, 4 Birch Avenue")
    add_place(db, "4_birch_ave", "4 Birch Avenue", raw="the residence at 4 Birch Avenue", analysis=78, event=2)
    # a count is no address: "P001" is another place in each meeting
    add_place(db, "P001", "6 Birch Avenue", raw="Fern Liquor Store, 6 Birch Avenue")
    add_place(db, "P001", "8 Birch Avenue", analysis=78, event=2)
    assert verdict(db, "2_birch_ave") == [(False,)] * 2
    assert verdict(db, "4_birch_ave") == [(True,)] * 2
    assert sorted(verdict(db, "P001")) == [(False,), (True,)]


def test_a_place_that_may_be_no_address_is_left_out(db):
    """"12 Fernwood" as a facility could be a name or a house: nobody has checked, so it isn't served."""
    add_place(db, "case", None, kind="facility", raw="12 Fernwood")
    assert verdict(db) == [(None,)]
    build(db)
    assert rows(db, "SELECT is_home FROM gold.event_place_home WHERE place_id = 'case'") == [(None,)]
    assert rows(db, "SELECT 1 FROM public.event_place_geocoded WHERE place_id = 'case'") == []


@pytest.mark.parametrize(
    ("said", "called_home"),
    [
        ("Variance for a porch at 2 Birch Avenue", True),
        ("Short-term rental at 2 Birch Avenue", True),
        ("Setback at 2 Birch Avenue", False),
        ("Residential zoning at 2 Birch Avenue", False),
    ],
)
def test_it_is_called_a_home_only_when_the_record_says_so(db, said, called_home):
    add_place(db, "2_birch_ave", "2 Birch Avenue")
    add_decision(db, "case", said, "2_birch_ave", ["2_birch_ave"])
    build(db)
    assert rows(db, "SELECT is_home, is_called_home FROM gold.event_place_home WHERE place_id = '2_birch_ave'") == [(True, called_home)]
    assert rows(db, "SELECT is_called_home FROM public.event_decision_home WHERE event_decision_id = 'case'") == [(called_home,)]


# ---- the public views stay up while the tables under them are built again ----


def test_a_rebuild_never_takes_a_public_view_away(db):
    dbt = build(db)
    count = "SELECT " + ", ".join(f"(SELECT count(*) FROM public.{t})" for t in TABLES)
    before = rows(db, count)
    # each build removes the old relation with everything that reads it, as dbt does
    for model in ("event_place_geocoded", "event_place_home", "event_decision_home"):
        dbt.build(model)
        assert rows(db, count) == before, model
