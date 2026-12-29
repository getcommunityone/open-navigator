"""#5528: a mapped address outside its own government gets no coordinates, and keeps its label.

Renders and executes the real dbt SQL and macros against TEMP tables on ``seeded_db``:
- ``dbt_project/macros/decision_text_match.sql`` and ``dbt_project/macros/point_outside_jurisdiction.sql``
- ``dbt_project/models/marts/decision_place_label.sql``
- ``dbt_project/tests/assert_decision_place_label_point_in_jurisdiction_5528.sql``

Every government below is invented and sits at 33 N, 87 W with an area of 28.27 square miles: a circle of radius 3
miles, so a point counts as outside from 6 miles away. One degree of latitude is 69 miles.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACROS = [
    REPO_ROOT / "dbt_project/macros/decision_text_match.sql",
    REPO_ROOT / "dbt_project/macros/point_outside_jurisdiction.sql",
]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/decision_place_label.sql"
POINT_TEST_SQL = (
    REPO_ROOT
    / "dbt_project/tests/assert_decision_place_label_point_in_jurisdiction_5528.sql"
)

LAT, LON = 33.0, -87.0

# decision -> (point's latitude, longitude, the government's area, whether the coordinates are kept)
CASES = {
    "centre": (LAT, LON, 28.27, True),
    "near_edge": (LAT + 5.5 / 69, LON, 28.27, True),
    "just_outside": (LAT + 6.5 / 69, LON, 28.27, False),
    # 0.1 degrees of longitude is 5.8 miles at 33 N. Read as 6.9 miles it would be wrongly dropped.
    "east_inside": (LAT, LON + 0.1, 28.27, True),
    "east_outside": (LAT, LON + 0.12, 28.27, False),
    "other_state": (45.0, -93.0, 28.27, False),
    # Nothing to measure against: the point isn't known to be outside, so it stays.
    "no_area": (45.0, -93.0, None, True),
    "no_point": (None, None, 28.27, False),
}


def _render(path: Path) -> str:
    env = jinja2.Environment()
    ctx = {"config": lambda **_kwargs: "", "ref": lambda name: f"tmp_{name}"}
    for macro_file in MACROS:
        if macro_file.exists():
            module = env.from_string(
                macro_file.read_text(encoding="utf-8")
            ).make_module(ctx)
            ctx.update(
                {
                    name: getattr(module, name)
                    for name in dir(module)
                    if not name.startswith("_")
                }
            )
    return env.from_string(path.read_text(encoding="utf-8")).render(**ctx)


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as c:
            c.execute(
                """
                CREATE TEMP TABLE tmp_event_decision (
                    event_decision_id text, analysis_id integer, primary_place_id text, place_refs jsonb,
                    extracted_at timestamptz
                );
                CREATE TEMP TABLE tmp_event_place_geocoded (
                    analysis_id integer, place_id text, place_type text, raw_text text, normalized_address text,
                    street_address text, place_city text, place_state_code text, latitude double precision,
                    longitude double precision, extracted_at timestamptz
                );
                CREATE TEMP TABLE tmp_int_event_decision__jurisdiction (
                    event_decision_id text, jurisdiction_id text, jurisdiction_geoid text, jurisdiction_name text,
                    jurisdiction_type text, state_code text
                );
                CREATE TEMP TABLE tmp_jurisdiction_county_crosswalk (
                    geoid text, name text, state_code text, county_fips text
                );
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, latitude numeric, longitude numeric, area_sq_miles numeric
                );
                """
            )
            for n, (key, (lat, lon, area, _kept)) in enumerate(CASES.items(), start=1):
                c.execute(
                    "INSERT INTO tmp_event_decision VALUES (%s, %s, 'p', '[\"p\"]', '2026-06-01')",
                    (key, n),
                )
                c.execute(
                    "INSERT INTO tmp_event_place_geocoded VALUES (%s, 'p', 'corridor', 'Example Road',"
                    " 'Example Road, Sampleton, AL', NULL, 'Sampleton', 'AL', %s, %s, '2026-06-01')",
                    (n, lat, lon),
                )
                c.execute(
                    "INSERT INTO tmp_int_event_decision__jurisdiction VALUES (%s, %s, NULL, 'Sampleton', 'city', 'AL')",
                    (key, f"sampleton_{key}"),
                )
                c.execute(
                    "INSERT INTO tmp_jurisdictions VALUES (%s, %s, %s, %s)",
                    (f"sampleton_{key}", LAT, LON, area),
                )
            c.execute(
                f"CREATE TEMP TABLE tmp_decision_place_label AS {_render(MODEL_SQL)}"
            )
            yield c
    finally:
        conn.rollback()
        conn.close()


@pytest.mark.db
def test_only_the_coordinates_of_outside_points_are_dropped(cur) -> None:
    cur.execute(
        "SELECT event_decision_id, place_label, latitude, longitude FROM tmp_decision_place_label"
    )
    rows = {key: (label, lat, lon) for key, label, lat, lon in cur.fetchall()}
    assert set(rows) == set(CASES)  # no row is lost
    for key, (lat, lon, _area, kept) in CASES.items():
        point = (pytest.approx(lat), pytest.approx(lon)) if kept else (None, None)
        assert rows[key] == ("Example Road, Sampleton, AL", *point), key


@pytest.mark.db
def test_dbt_test_fails_on_a_served_point_outside(cur) -> None:
    sql = _render(POINT_TEST_SQL)
    cur.execute(sql)
    assert cur.fetchall() == []
    cur.execute(
        "UPDATE tmp_decision_place_label SET latitude = 45, longitude = -93 WHERE event_decision_id = 'centre'"
    )
    cur.execute(sql)
    assert [r[0] for r in cur.fetchall()] == ["centre"]
