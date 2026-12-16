"""#3472: a decision takes its government from its meeting, most specific first.

Renders and executes the real dbt SQL and macros:
- ``dbt_project/macros/meeting_jurisdiction_label.sql``
- ``dbt_project/models/intermediate/int_civic__decision_place.sql``
- ``dbt_project/models/marts/decision_place_review.sql``
- ``dbt_project/tests/assert_item_interestingness_jurisdiction_unmatched_share.sql``
against TEMP tables on ``seeded_db``. Each meeting below is one rule: the video's government first, then
event_meeting.jurisdiction when it is an id, then the name match ("Sherborn, MA", "sherborn_massachusetts",
"City of Vader, Washington", "municipality_0177256", regional school districts); a county never replaces a place
in it, a town is never rolled up to its county, and conflicts land on the review list.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
LABEL_MACROS = REPO_ROOT / "dbt_project/macros/meeting_jurisdiction_label.sql"
PLACE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_civic__decision_place.sql"
REVIEW_SQL = REPO_ROOT / "dbt_project/models/marts/decision_place_review.sql"
SHARE_TEST_SQL = REPO_ROOT / "dbt_project/tests/assert_item_interestingness_jurisdiction_unmatched_share.sql"

# (jurisdiction_id, name, type, state_code, geoid, is_government, governing_basis, governing_jurisdiction_id)
JURISDICTIONS = [
    ("alabama", "Alabama", "state", "AL", "01", True, None, None),
    ("massachusetts", "Massachusetts", "state", "MA", "25", True, None, None),
    ("new_hampshire", "New Hampshire", "state", "NH", "33", True, None, None),
    ("washington", "Washington", "state", "WA", "53", True, None, None),
    ("wisconsin", "Wisconsin", "state", "WI", "55", True, None, None),
    ("michigan", "Michigan", "state", "MI", "26", True, None, None),
    ("russell_01113", "Russell County", "county", "AL", "01113", True, None, None),
    ("phenix_city_0159472", "Phenix City", "city", "AL", "0159472", True, None, None),
    ("montgomery_01101", "Montgomery County", "county", "AL", "01101", True, None, None),
    ("montgomery_0151000", "Montgomery", "city", "AL", "0151000", True, None, None),
    ("tuscaloosa_01125", "Tuscaloosa County", "county", "AL", "01125", True, None, None),
    ("tuscaloosa_0177256", "Tuscaloosa", "city", "AL", "0177256", True, None, None),
    ("jackson_0138152", "Jackson", "city", "AL", "0138152", True, None, None),
    ("jackson_26075", "Jackson County", "county", "MI", "26075", True, None, None),
    ("norfolk_25021", "Norfolk County", "county", "MA", "25021", True, None, None),
    ("dover_2502117405", "Dover", "town", "MA", "2502117405", True, None, None),
    ("dover_2517370", "Dover", "city", "MA", "2517370", False, "town_or_township", "dover_2502117405"),
    ("sherborn_2501761380", "Sherborn", "town", "MA", "2501761380", True, None, None),
    ("dover_sherborn_school_district_2504410", "Dover-Sherborn School District", "school_district", "MA",
     "2504410", False, None, None),
    ("dover_3318820", "Dover", "city", "NH", "3318820", True, None, None),
    ("vader_5373780", "Vader", "city", "WA", "5373780", True, None, None),
    ("st_clair_26147", "St. Clair County", "county", "MI", "26147", True, None, None),
    ("st_clair_2670680", "St. Clair", "city", "MI", "2670680", True, None, None),
    ("kootenai_16055", "Kootenai County", "county", "ID", "16055", True, None, None),
    ("kootenai_1644200", "Kootenai", "city", "ID", "1644200", True, None, None),
    ("macon_37113", "Macon County", "county", "NC", "37113", True, None, None),
    ("macon_3740540", "Macon", "city", "NC", "3740540", True, None, None),
    ("idaho", "Idaho", "state", "ID", "16", True, None, None),
    ("north_carolina", "North Carolina", "state", "NC", "37", True, None, None),
    ("plymouth_25023", "Plymouth County", "county", "MA", "25023", True, None, None),
    ("brockton_2509000", "Brockton", "city", "MA", "2509000", True, None, None),
    ("jefferson_5504537875", "Jefferson", "town", "WI", "5504537875", True, None, None),
    ("jefferson_5505537925", "Jefferson", "town", "WI", "5505537925", True, None, None),
]

CROSSWALK = [
    ("0159472", "01113"),
    ("0151000", "01101"),
    ("0138152", "01063"),
    ("2509000", "25023"),
    ("2502117405", "25021"),
    ("2670680", "26147"),
    ("1644200", "16055"),
    ("3740540", "37185"),  # Macon, NC lies in Warren County, not Macon County
]

# (event_meeting_id, video_id, state_code, jurisdiction, jurisdiction_name, video's government)
MEETINGS = [
    (1, "v1", "AL", "phenix_city_0159472", None, "russell_01113"),  # video county, meeting a city in it
    (2, "v2", "AL", "montgomery_01101", None, "montgomery_0151000"),  # meeting county, video the city
    (3, "v3", "MA", "dover_2517370", None, "dover_2502117405"),  # census place the video's town governs
    (4, "v4", "MA", "dover_2517370", None, "sherborn_2501761380"),  # another town: review
    (5, "v5", "MA", "sherborn_2501761380", None, None),  # meeting id only
    (6, "v6", "MA", "Sherborn, MA", None, None),
    (7, "v7", "MA", "sherborn_massachusetts", None, None),
    (8, "v8", "WA", "City of Vader, Washington", "Vader city", None),
    (9, "v9", "AL", "municipality_0177256", None, None),  # geoid suffix
    (10, "v10", "MA", "Dover, New Hampshire", None, None),  # names another state: review, no guess
    (11, "v11", "AL", None, "Tuscaloosa", None),  # the city, never the county of the same name
    (12, "v12", "MA", "Dover-Sherborn Regional School District", None, None),
    (13, "v13", "MA", "Nowhere Special", None, None),  # unmatched: null, never a county
    (14, "v14", "MI", "jackson_0138152", None, "jackson_26075"),  # city in another state: video kept, review
    (15, "v15", "WI", "Jefferson", None, None),  # two town governments: ambiguous
    (16, "v16", "MA", None, None, "norfolk_25021"),  # video county; the decision's own text can't refine it
    (17, "v17", "MA", "City of Brockton, Massachusetts", None, "plymouth_25023"),  # meeting names a city in it
    (18, "v18", "MI", "st_clair_2670680", None, "st_clair_26147"),  # county board filed under the city: county, review
    (19, "v19", "ID", "Kootenai, Idaho", "Kootenai County", "kootenai_16055"),  # county board: no refinement
    (20, "v20", "NC", "macon_3740540", None, "macon_37113"),  # same name, but not in that county: review
    # alias seed path (#3505). The fixture district's geoid is synthetic; the alias
    # points at that fixture row, not the real NCES LEA.
    (21, "v21", "MA", "dover_sherburne_regional_school_district", None, None),
]

# meeting body (event_meeting.body_name); others are "City Council"
BODIES = {
    12: "School Committee",
    18: "St. Clair County Board of Commissioners",
    19: "Kootenai County Board of Commissioners",
    20: "Board of Commissioners",
}

# decision text per meeting (event_decision.jurisdiction_name); others are NULL
DECISION_NAMES = {16: "Dover"}

# (meeting_id, jurisdiction_id, jurisdiction_source, review_reason)
EXPECTED = {
    1: ("phenix_city_0159472", "meeting", None),
    2: ("montgomery_0151000", "meeting_video", None),
    3: ("dover_2502117405", "meeting_video", None),
    4: ("sherborn_2501761380", "meeting_video", "meeting_video_disagree"),
    5: ("sherborn_2501761380", "meeting", None),
    6: ("sherborn_2501761380", "name_match", None),
    7: ("sherborn_2501761380", "name_match", None),
    8: ("vader_5373780", "name_match", None),
    9: ("tuscaloosa_0177256", "name_match", None),
    10: (None, None, "state_conflict"),
    11: ("tuscaloosa_0177256", "name_match", None),
    12: ("dover_sherborn_school_district_2504410", "name_match", None),
    13: (None, None, "unmatched"),
    14: ("jackson_26075", "meeting_video", "meeting_video_disagree"),
    15: (None, None, "ambiguous_name"),
    16: ("norfolk_25021", "meeting_video", None),
    17: ("brockton_2509000", "name_match", None),
    18: ("st_clair_26147", "meeting_video", "meeting_video_disagree"),
    19: ("kootenai_16055", "meeting_video", None),
    20: ("macon_37113", "meeting_video", "meeting_video_disagree"),
    21: ("dover_sherborn_school_district_2504410", "name_match", None),
}


def _render(path: Path) -> str:
    env = jinja2.Environment()
    ctx = {
        "config": lambda **_kwargs: "",
        "ref": lambda name: f"tmp_{name}",
        "var": lambda _name, default=None: default,
        "execute": False,
    }
    macros = env.from_string(LABEL_MACROS.read_text(encoding="utf-8")).make_module(ctx)
    ctx["meeting_jurisdiction_label_key"] = macros.meeting_jurisdiction_label_key
    ctx["meeting_jurisdiction_label_type_hint"] = macros.meeting_jurisdiction_label_type_hint
    return env.from_string(path.read_text(encoding="utf-8")).render(**ctx)


@pytest.mark.db
def test_decision_place_precedence_and_review(seeded_db: str) -> None:
    """Meeting first, the most specific government wins, and every conflict or failure is listed for review."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_event_decision (
                    event_decision_id text, analysis_id integer, jurisdiction_name text, state_code text,
                    extracted_at timestamptz
                );
                CREATE TEMP TABLE tmp_event_meeting (
                    event_meeting_id integer, video_id text, state_code text, jurisdiction text,
                    jurisdiction_name text, body_name text
                );
                CREATE TEMP TABLE tmp_meeting_video_jurisdiction (video_id text, jurisdiction_id text);
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, name text, jurisdiction_type text, state_code text, geoid text,
                    is_government boolean, governing_basis text, governing_jurisdiction_id text
                );
                CREATE TEMP TABLE tmp_jurisdiction_county_crosswalk (geoid text, county_fips text);
                CREATE TEMP TABLE tmp_jurisdiction_label_alias (nces_id text, label_key text);
                """
            )
            cur.execute(
                "INSERT INTO tmp_jurisdiction_label_alias VALUES (%s, %s)",
                ("2504410", "dover sherburne school district"),
            )
            cur.executemany("INSERT INTO tmp_jurisdictions VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", JURISDICTIONS)
            cur.executemany("INSERT INTO tmp_jurisdiction_county_crosswalk VALUES (%s, %s)", CROSSWALK)
            for mid, video, state, jur, jur_name, video_gov in MEETINGS:
                cur.execute(
                    "INSERT INTO tmp_event_meeting VALUES (%s, %s, %s, %s, %s, %s)",
                    (mid, video, state, jur, jur_name, BODIES.get(mid, "City Council")),
                )
                if video_gov:
                    cur.execute("INSERT INTO tmp_meeting_video_jurisdiction VALUES (%s, %s)", (video, video_gov))
                # an older extraction of the same decision must not count
                for extracted in ("2026-11-01T00:00:00Z", "2026-12-01T00:00:00Z"):
                    cur.execute(
                        "INSERT INTO tmp_event_decision VALUES (%s, %s, %s, NULL, %s)",
                        (f"d{mid}", mid, DECISION_NAMES.get(mid), extracted),
                    )

            cur.execute(f"CREATE TEMP TABLE tmp_int_civic__decision_place AS {_render(PLACE_SQL)}")
            cur.execute(
                "SELECT meeting_id, jurisdiction_id, jurisdiction_source, review_reason, state_code "
                "FROM tmp_int_civic__decision_place"
            )
            rows = cur.fetchall()
            assert len(rows) == len(MEETINGS)
            got = {mid: (jid, src, reason) for mid, jid, src, reason, _state in rows}
            for mid, expected in EXPECTED.items():
                assert got[mid] == expected, f"meeting {mid}"
            # state follows the resolved government; an unresolved decision keeps the meeting's
            states = {mid: state for mid, *_rest, state in rows}
            assert states[14] == "MI" and states[10] == "MA"

            cur.execute(f"CREATE TEMP TABLE tmp_decision_place_review AS {_render(REVIEW_SQL)}")
            cur.execute("SELECT event_meeting_id, reason, unresolved_decision_count FROM tmp_decision_place_review")
            review = {mid: (reason, unresolved) for mid, reason, unresolved in cur.fetchall()}
            assert review == {
                4: ("meeting_video_disagree", 0),
                10: ("state_conflict", 1),
                13: ("unmatched", 1),
                14: ("meeting_video_disagree", 0),
                15: ("ambiguous_name", 1),
                18: ("meeting_video_disagree", 0),
                20: ("meeting_video_disagree", 0),
            }

            # The share test fails above 5% unmatched and reports the figure.
            share_sql = _render(SHARE_TEST_SQL)
            cur.execute(
                "CREATE TEMP TABLE tmp_item_interestingness AS "
                "SELECT g AS event_decision_id, CASE WHEN g <= 6 THEN NULL ELSE 'x' END AS jurisdiction_id "
                "FROM generate_series(1, 100) AS g"
            )
            cur.execute(share_sql)
            assert [(d, u) for d, u, *_ in cur.fetchall()] == [(100, 6)]
            cur.execute("UPDATE tmp_item_interestingness SET jurisdiction_id = 'x' WHERE event_decision_id <= 2")
            cur.execute(share_sql)
            assert cur.fetchall() == []
    finally:
        conn.rollback()
        conn.close()
