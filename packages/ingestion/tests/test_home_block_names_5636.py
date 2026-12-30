"""A private home's area is its block by the streets around it when 10 or more homes are in it, else its tract in words (#5636).

Runs the real dbt SQL on a throwaway Postgres cluster (dbt_sql.py) and reads made-up county files. No network. Every address,
street and town here is made up.
"""

from __future__ import annotations

import io
import json
import zipfile

import dbt_sql
import httpx
import pytest
import shapefile
from ingestion.census import block_streets
from ingestion.geocode import home_tracts
from ingestion.geocode.census_batch import (
    VINTAGE_2020,
    CensusBatchGeocoder,
    CensusGeocodeResult,
)
from test_home_address_tracts_5560 import (
    GROUP,
    HOMES,
    POINT,
    TRACT,
    TRACT_POINT,
    build,
    cluster,  # noqa: F401 (fixture)
    db,  # noqa: F401 (fixture)
    fake_groups,
    filled,
    rows,
    url,  # noqa: F401 (fixture)
)

pytestmark = pytest.mark.skipif(dbt_sql.BIN is None, reason="needs the Postgres server binaries for a throwaway cluster")

BLOCK = TRACT + "1004"  # 24 homes, four streets
SMALL = TRACT + "1005"  # 9 homes, the same streets
CREEK = TRACT + "1006"  # 40 homes, but a creek and a rail line are most of its outline
BLOCK_POINT = (30.41, -88.41)
ZIP = "36600"
BLOCK_AREA = "the Census block bounded by 2nd St, 3rd St, Birch Ave and Cedar Ave (ZIP 36600)"
TRACT_AREA = "northeast Fernwood near Alder Blvd and I-99 (ZIP 36600)"
SQUARE = {"Cedar Ave": 90, "Birch Ave": 80, "3rd St": 60, "2nd St": 55, "Tiny Ct": 5}


def add_census(cur, blocks=None, roads=None, town=("0112345", "city", "Fernwood", 30.32, -88.50, 40.0, 50_000), people=1000, zips=(ZIP, ZIP, ZIP)):
    cur.execute(block_streets.CREATE_SQL)
    given = blocks if blocks is not None else [
        (BLOCK, 24, SQUARE, 300), (SMALL, 9, SQUARE, 300), (CREEK, 40, {"Cedar Ave": 90, "Birch Ave": 50}, 300),
    ]  # fmt: skip
    for (geoid, homes, streets, outline), zcta in zip(given, zips, strict=False):
        cur.execute(f"INSERT INTO {block_streets.BLOCKS} VALUES (%s, %s, %s, %s, %s)", [geoid, homes, outline, *BLOCK_POINT])
        cur.execute("INSERT INTO bronze.bronze_census_block_2020 VALUES (%s, '01', '097', %s, NULL, %s, %s)",
                    [geoid, town[0][2:] if town and town[1] == "city" else None, people, zcta])  # fmt: skip
        for name, long in streets.items():
            cur.execute(f"INSERT INTO {block_streets.STREETS} VALUES (%s, %s, 'S1400', %s)", [geoid, name, long])
    for name, long in (roads if roads is not None else {"I- 99": 900, "Alder Blvd E": 700, "Alder Blvd": 700, "Oak Hwy": 300}).items():
        cur.execute(f"INSERT INTO {block_streets.ROADS} VALUES (%s, %s, 'S1200', %s)", [TRACT, name, long])
    places = [("01097", "county", "Mobile County", 30.7, -88.2, 1200.0, 400_000), *([town] if town else [])]
    for geoid, kind, *rest in places:
        cur.execute("INSERT INTO gold.jurisdictions VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true)", [f"j{geoid}", geoid, kind, *rest])


def areas(cur):
    dbt_sql.DbtSql(cur).build("int_census__home_area")
    return dict(rows(cur, "SELECT area_geoid, area_name FROM gold.int_census__home_area"))


@pytest.fixture
def empty(url):  # noqa: F811
    yield from filled(url, "")


# ---- the names ----


def test_a_block_with_ten_homes_is_named_by_its_streets_and_a_smaller_one_is_not(empty):
    add_census(empty)
    assert areas(empty) == {BLOCK: BLOCK_AREA, TRACT: TRACT_AREA}  # SMALL has 9 homes; CREEK has too little street around it


@pytest.mark.parametrize(
    ("homes", "streets", "name"),
    [
        (10, {"2nd St": 150, "Birch Ave": 150}, "the Census block bounded by 2nd St and Birch Ave"),
        (9, {"2nd St": 150, "Birch Ave": 150}, None),
        (None, {"2nd St": 150, "Birch Ave": 150}, None),  # no count: we don't know that it has 10
        (24, {"Birch Ave": 300}, None),  # one street names no block
        (24, {"N Birch Ave": 100, "Birch Ave": 100}, None),  # and two parts of one street are one street
        (24, {"Birch Ave": 100, "Birch Ave E": 60, "2nd St": 100}, "the Census block bounded by 2nd St and Birch Ave"),
        (24, {"E St": 100, "F St NW": 100}, "the Census block bounded by E St and F St NW"),
        (24, {"Hwy 9 S": 50, "State Rte 9": 100, "2nd St": 100}, "the Census block bounded by 2nd St and State Rte 9"),
        (24, {"I- 99": 100, "US Hwy 8": 100}, "the Census block bounded by US Hwy 8 and I-99"),
        (24, {"Alley": 150, "2nd St": 150}, None),
    ],
)  # fmt: skip
def test_what_names_a_block(empty, homes, streets, name):
    add_census(empty, blocks=[(BLOCK, homes, streets, 300)])
    assert areas(empty).get(BLOCK) == (name and f"{name} (ZIP {ZIP})")


@pytest.mark.parametrize(
    ("town", "roads", "name"),
    [
        # a block at 30.41, -88.41, and the town's own point and size
        (("0112345", "city", "Fernwood", 30.41, -88.42, 40.0, 50_000), {}, "central Fernwood"),
        (("0112345", "city", "Fernwood", 30.41, -88.60, 40.0, 50_000), {"Oak Hwy": 900}, "east Fernwood near Oak Hwy"),
        (("0112345", "city", "Fernwood", 30.60, -88.41, 40.0, 50_000), {"Oak Hwy": 100}, "south Fernwood"),  # a road that only touches it
        (("0112345", "city", "Fernwood", 30.60, -88.41, 40.0, 3_000), {"Oak Hwy": 900}, "the Fernwood area near Oak Hwy"),
        (None, {"Hwy 9 S": 500, "State Rte 9": 900}, "southwest Mobile County near State Rte 9"),
    ],
)  # fmt: skip
def test_what_names_a_tract(empty, town, roads, name):
    add_census(empty, town=town, roads=roads)
    assert areas(empty)[TRACT] == f"{name} (ZIP {ZIP})"


@pytest.mark.parametrize(
    ("zips", "block", "tract"),
    [
        (("36601", "36602", "36602"), " (ZIP 36601)", " (ZIP 36602)"),  # the block has its own, the tract the one most of its people have
        (("36601", "36602", None), " (ZIP 36601)", ""),  # no ZIP has more than half of the tract's people
        ((None, None, None), "", ""),
    ],
)
def test_the_zip_code_ends_the_name(empty, zips, block, tract):
    add_census(empty, zips=zips)
    assert areas(empty) == {BLOCK: BLOCK_AREA.replace(f" (ZIP {ZIP})", block), TRACT: TRACT_AREA.replace(f" (ZIP {ZIP})", tract)}


# ---- what is served ----


def in_block(cur, block, slugs=tuple(HOMES)):
    cur.execute("ALTER TABLE bronze.place_home_tract ADD COLUMN IF NOT EXISTS block_geoid text")
    cur.execute("UPDATE bronze.place_home_tract SET block_geoid = %s WHERE event_place_id = ANY(SELECT md5('1_' || s) FROM unnest(%s) s)", [block, list(slugs)])


@pytest.mark.parametrize("mode", ["view", "materialize"])
@pytest.mark.parametrize(
    ("block", "area", "point", "source"),
    [
        (BLOCK, BLOCK_AREA, BLOCK_POINT, "census_block"),
        (SMALL, TRACT_AREA, TRACT_POINT, "census_tract"),
        (CREEK, TRACT_AREA, TRACT_POINT, "census_tract"),
        (None, TRACT_AREA, TRACT_POINT, "census_tract"),
        ("010979999001004", TRACT_AREA, TRACT_POINT, "census_tract"),  # a block outside the home's tract is a wrong match
    ],
)  # fmt: skip
def test_a_home_is_served_as_its_area_with_the_pin_inside_it(db, mode, block, area, point, source):  # noqa: F811
    add_census(db)
    in_block(db, block)
    build(db, mode)
    served = rows(db, "SELECT DISTINCT area_name, latitude, longitude, geocode_source, location_is_approximate, tract_geoid "
                      "FROM public.event_place_geocoded WHERE location_is_approximate")  # fmt: skip
    assert served == [(area, *point, source, True, TRACT)]
    assert set(rows(db, "SELECT area_name FROM public.event_decision_home")) == {(area,)}
    labels = {r[0] for r in rows(db, "SELECT place_label FROM public.decision_place_label WHERE location_is_approximate")}
    assert labels == {f"An address in {area}", f"A home in {area}"}
    # neither a code of the block or block group, nor the home's address or own point, is anywhere in what is served
    for table in ("event_place_geocoded", "event_decision_home", "decision_place_label", "event_decision_place", "event_decision"):
        text = json.dumps(rows(db, f"SELECT to_jsonb(t) - 'headline' - 'decision_statement' FROM public.{table} t"))
        assert not [w for w in (GROUP, str(block), "Oak Street", "12_oak", str(POINT[0]), str(POINT[1])) if w in text]


def test_a_decision_about_homes_in_two_blocks_names_their_tract(db):  # noqa: F811
    from test_home_address_tracts_5560 import add_decision

    add_census(db)
    in_block(db, BLOCK)
    in_block(db, SMALL, ["12_oak_st"])
    add_decision(db, "case", "Setbacks at 12 Oak Street and 9 Park Avenue", "12_oak_st", ["9_park_ave"])
    build(db)
    assert rows(db, "SELECT area_name FROM public.event_decision_home WHERE event_decision_id = 'case'") == [(TRACT_AREA,)]


# ---- the lookup of the block ----


def with_block(addresses):
    return [CensusGeocodeResult(a.record_id, True, *POINT, a.street, BLOCK) for a in addresses]


def test_a_home_looked_up_before_is_asked_about_once_more_for_its_block_only(url, db):  # noqa: F811
    dbt_sql.DbtSql(db).build("stg_places__home_address")
    kept = "SELECT event_place_id, tract_geoid, block_group_geoid, looked_up_at FROM bronze.place_home_tract ORDER BY 1"
    before = rows(db, kept)
    assert home_tracts.run(url, geocode=with_block, block_groups=fake_groups) == {"homes": 0, "with_tract": 0, "with_block": len(HOMES)}
    assert rows(db, kept) == before
    assert rows(db, "SELECT DISTINCT block_geoid FROM bronze.place_home_tract") == [(BLOCK,)]

    def never(addresses):
        raise AssertionError("asked again")

    assert home_tracts.run(url, geocode=never, block_groups=fake_groups)["with_block"] == 0


def test_the_lookup_asks_for_2020_blocks(monkeypatch):
    sent = {}

    class Answer(io.BytesIO):
        pass

    def fake(request, timeout):
        sent["url"], sent["body"] = request.full_url, request.data.decode()
        return Answer(b"")

    monkeypatch.setattr("urllib.request.urlopen", fake)
    from ingestion.geocode.census_batch import CensusAddress

    CensusBatchGeocoder(include_geographies=True, vintage=VINTAGE_2020).geocode_batch([CensusAddress("1", "1 Test St")])
    assert sent["url"].endswith("/geographies/addressbatch") and "Census2020_Current" in sent["body"]


# ---- the county files ----


def layer(kind, fields, records):
    parts = {ext: io.BytesIO() for ext in ("shp", "shx", "dbf")}
    w = shapefile.Writer(**parts, shapeType=shapefile.POLYLINE)
    for name, how in fields:
        w.field(name, *how)
    for line, record in records:
        w.line([line])
        w.record(*record)
    w.close()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for ext, data in parts.items():
            z.writestr(f"tl_2020_01097_{kind}.{ext}", data.getvalue())
    return out.getvalue()


TEXT, NUMBER = ("C", 40), ("N", 12)
#: Two blocks side by side in the home's tract (faces 1 and 2), and one in the next tract (face 3).
FACES = layer(
    "faces",
    [("TFID", NUMBER), ("STATEFP20", TEXT), ("COUNTYFP20", TEXT), ("TRACTCE20", TEXT), ("BLOCKCE20", TEXT), ("ATOTAL", NUMBER), ("INTPTLAT", TEXT), ("INTPTLON", TEXT)],
    [([[0, 0], [1, 1]], (i, "01", "097", tract, block, size, lat, "-088.4100000")) for i, tract, block, size, lat in (
        (1, TRACT[5:], "1004", 50, "+30.4100000"), (4, TRACT[5:], "1004", 10, "+30.9900000"), (2, TRACT[5:], "1005", 50, "+30.4200000"), (3, "009900", "1001", 50, "+30.4300000"))],
)  # fmt: skip
D = 0.001  # about 111 metres north to south
EDGES = layer(
    "edges",
    [("TFIDL", NUMBER), ("TFIDR", NUMBER), ("FULLNAME", TEXT), ("MTFCC", TEXT), ("ROADFLG", TEXT)],
    [
        ([[-88, 30], [-88, 30 + D]], (1, 2, "Birch Ave", "S1400", "Y")),
        ([[-88, 30], [-88, 30 + D]], (1, 3, "Alder Blvd", "S1200", "Y")),
        ([[-88, 30], [-88, 30 + D]], (1, 3, "Fern Creek", "H3010", "N")),
        ([[-88, 30], [-88, 30 + D]], (1, 4, "Inside Ln", "S1400", "Y")),  # both sides are the same block
        ([[-88, 30], [-88, 30 + D]], (2, 2, "I- 99", "S1100", "Y")),  # through a block: a road of the tract, and no bound
        ([[-88, 30], [-88, 30 + D]], (3, 3, "Far Hwy", "S1200", "Y")),
    ],
)


def test_only_a_street_with_another_block_on_its_other_side_bounds_a_block():
    found = block_streets.read_county(EDGES, FACES, {TRACT})
    assert {k: round(sum(c.values())) for k, c in found.streets.items()} == {
        (BLOCK, "Birch Ave"): 111, (SMALL, "Birch Ave"): 111, (BLOCK, "Alder Blvd"): 111,
    }  # fmt: skip
    assert {b: round(m) for b, m in found.outline.items()} == {BLOCK: 334, SMALL: 111}  # the creek counts in the outline
    assert set(found.roads) == {(TRACT, "Alder Blvd"), (TRACT, "I- 99")}
    assert found.point[BLOCK] == (30.41, -88.41)  # the point of its larger piece


def test_each_county_is_loaded_once_and_a_missing_one_does_not_stop_the_rest(url, db):  # noqa: F811
    db.execute("INSERT INTO bronze.place_home_tract (event_place_id, tract_geoid) VALUES ('x', '55001000100'), ('ct', '09110000100')")
    asked = []

    def fetch(county):
        asked.append(county)
        if county == "55001":
            raise httpx.HTTPStatusError("no", request=httpx.Request("GET", "https://example.org"), response=httpx.Response(404))
        return EDGES, FACES, {BLOCK: 24, SMALL: 9}

    assert block_streets.run(url, fetch=fetch) == {"counties": 1, "blocks": 2, "missing": 1}
    assert sorted(asked) == ["01097", "55001"]  # Connecticut's new county codes are not in the 2020 files
    assert rows(db, f"SELECT block_geoid, housing_units FROM {block_streets.BLOCKS} ORDER BY 1") == [(BLOCK, 24), (SMALL, 9)]
    asked.clear()
    assert block_streets.run(url, fetch=fetch, counties=["01097"])["counties"] == 0 and asked == []


def test_the_count_of_homes_is_read_by_block():
    assert block_streets.parse_housing([["H1_001N", "state", "county", "tract", "block"], ["24", "01", "097", "000001", "1004"]]) == {"010970000011004": 24}


def test_a_database_with_no_home_looked_up_yet_is_left_alone(url):  # noqa: F811
    assert block_streets.run(url, fetch=None) == {"counties": 0, "blocks": 0, "missing": 0}
