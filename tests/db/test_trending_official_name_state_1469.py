"""#1469: tie the public-official name exception in trending terms to the official's state_code.

Renders and executes the real dbt SQL for:
- ``int_trending_term__official_name.sql``
- ``int_trending_term__sample_term.sql``
- ``int_trending_term__candidate.sql``
- ``trending_term.sql``
against throwaway TEMP tables on ``seeded_db`` so out-of-state official names are proven to be dropped as
``person_name`` and cannot leak into another state's trending list.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_NAME_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__official_name.sql"
SAMPLE_TERM_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__sample_term.sql"
CANDIDATE_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__candidate.sql"
TRENDING_TERM_SQL = REPO_ROOT / "dbt_project/models/marts/trending_term.sql"


def _render(path: Path, vars_override: dict | None = None) -> str:
    overrides = vars_override or {}
    env = jinja2.Environment()
    return env.from_string(path.read_text(encoding="utf-8")).render(
        config=lambda **_kwargs: "",
        ref=lambda name: f"tmp_{name}",
        var=lambda name, default=None: overrides.get(name, default),
    )


@pytest.mark.db
def test_official_name_exception_requires_matching_state(seeded_db: str) -> None:
    """Out-of-state official names are dropped as person_name; multi-state names only surface in the official's state."""
    official_sql = _render(OFFICIAL_NAME_SQL)
    sample_sql = _render(SAMPLE_TERM_SQL)
    candidate_sql = _render(
        CANDIDATE_SQL,
        {
            "trending_sample_min_meetings": 3,
            "trending_sample_min_jurisdictions": 2,
            "trending_max_doc_share": 0.35,
            "trending_name_ratio": 0.25,
        },
    )
    mart_sql = _render(
        TRENDING_TERM_SQL,
        {
            "trending_year_a": 2025,
            "trending_year_b": 2026,
            "trending_min_meetings_b": 2,
            "trending_min_jurisdictions": 2,
            "trending_state_min_meetings_b": 2,
            "trending_state_min_jurisdictions": 2,
            "trending_max_jurisdiction_share": 1.0,
        },
    )

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_person_government (full_name text, state_code text);
                CREATE TEMP TABLE tmp_legislator (full_name text, state_code text);
                CREATE TEMP TABLE tmp_int_trending_term__meeting (
                    video_id text,
                    meeting_date date,
                    meeting_year int,
                    state_code text,
                    state text,
                    jurisdiction_key text,
                    has_turns boolean,
                    counted boolean
                );
                CREATE TEMP TABLE tmp_int_meeting_comment__flags (
                    video_id text,
                    comment_index int,
                    comment_text text,
                    is_public_comment boolean,
                    possible_minor boolean
                );
                CREATE TEMP TABLE tmp_trending_term_excluded (term text, match text);
                CREATE TEMP TABLE tmp_trending_term_common_word (term text);
                CREATE TEMP TABLE tmp_trending_term_public_figure (term text);
                CREATE TEMP TABLE tmp_trending_term_sensitive (term text, category text);
                CREATE TEMP TABLE tmp_int_trending_term__name_lexicon (
                    word text, n_given int, n_surname int
                );
                CREATE TEMP TABLE tmp_jurisdictions (name text, population int);
                CREATE TEMP TABLE tmp_int_trending_term__jurisdiction_year (
                    term_key text,
                    state_code text,
                    jurisdiction_key text,
                    meeting_year int,
                    meetings int,
                    latest_meeting_date date
                );
                CREATE TEMP TABLE tmp_int_trending_term__hot (
                    term_key text,
                    hot_score numeric,
                    hot_speakers int
                );
                """
            )

            # Officials roster:
            # - Sam Carter serves ONLY in WA (must NOT unlock GA meetings saying "sam carter")
            # - Dana Brooks serves in GA (unlocks GA meetings saying "dana brooks" and "mayor dana brooks")
            # - Morgan Lee serves ONLY in GA (unlocks GA, NOT TX, even if said in both states)
            # - Riley Quinn has NULL state_code (must NOT unlock any state)
            cur.executemany(
                "INSERT INTO tmp_person_government VALUES (%s, %s)",
                [
                    ("Sam Carter", "wa"),
                    ("Dana Brooks", "GA"),
                    ("Riley Quinn", None),
                    ("Riley Quinn", "   "),
                ],
            )
            cur.executemany(
                "INSERT INTO tmp_legislator VALUES (%s, %s)",
                [
                    ("Morgan Lee", "GA"),
                    ("Dana Brooks", "AL"),
                ],
            )

            # Name lexicon: all these first/last names are recognized as person-name words.
            cur.executemany(
                "INSERT INTO tmp_int_trending_term__name_lexicon VALUES (%s, %s, %s)",
                [
                    ("sam", 50, 0),
                    ("carter", 0, 50),
                    ("dana", 50, 0),
                    ("brooks", 0, 50),
                    ("morgan", 50, 0),
                    ("lee", 0, 50),
                    ("riley", 50, 0),
                    ("quinn", 0, 50),
                    ("martin", 50, 0),
                    ("luther", 50, 50),
                    ("king", 0, 50),
                ],
            )
            cur.execute("INSERT INTO tmp_trending_term_public_figure VALUES ('martin luther king')")

            # Seed 25 counted meetings in GA and 25 in TX for both 2025 & 2026 so trending_term's
            # recorded >= 20 floor passes for both states.
            meetings = []
            comments = []
            for idx in range(25):
                for year, suffix in ((2025, "a"), (2026, "b")):
                    ga_vid = f"ga_{suffix}_{idx:02d}"
                    tx_vid = f"tx_{suffix}_{idx:02d}"
                    ga_jur = f"ga_city_{idx % 4}"
                    tx_jur = f"tx_city_{idx % 4}"
                    meetings.append((ga_vid, f"{year}-06-01", year, "GA", "Georgia", ga_jur, True, True))
                    meetings.append((tx_vid, f"{year}-06-01", year, "TX", "Texas", tx_jur, True, True))
                    if year == 2026 and idx < 4:
                        comments.append(
                            (
                                ga_vid,
                                1,
                                (
                                    "sam carter and mayor sam carter spoke alongside dana brooks and mayor dana brooks "
                                    "and morgan lee and riley quinn and martin luther king"
                                ),
                                True,
                                False,
                            )
                        )
                        comments.append(
                            (
                                tx_vid,
                                1,
                                "morgan lee and martin luther king spoke about zoning reform",
                                True,
                                False,
                            )
                        )
                    elif year == 2026:
                        comments.append((ga_vid, 1, "sidewalk repair budget", True, False))
                        comments.append((tx_vid, 1, "stormwater drainage budget", True, False))
            cur.executemany(
                "INSERT INTO tmp_int_trending_term__meeting VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                meetings,
            )
            cur.executemany(
                "INSERT INTO tmp_int_meeting_comment__flags VALUES (%s,%s,%s,%s,%s)",
                comments,
            )

            # Build intermediate tables using the real rendered dbt SQL.
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__official_name AS {official_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__sample_term AS {sample_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__candidate AS {candidate_sql}")

            # 1. Verify official_name grain is (name_key, state_code) and drops null/blank states.
            cur.execute("SELECT name_key, state_code FROM tmp_int_trending_term__official_name ORDER BY 1, 2")
            officials = cur.fetchall()
            assert officials == [
                ("dana brooks", "AL"),
                ("dana brooks", "GA"),
                ("morgan lee", "GA"),
                ("sam carter", "WA"),
            ]

            # 2. Verify sample_term carries sample_states.
            cur.execute(
                "SELECT term, sample_states FROM tmp_int_trending_term__sample_term "
                "WHERE term IN ('sam carter', 'dana brooks', 'morgan lee') ORDER BY term"
            )
            assert cur.fetchall() == [
                ("dana brooks", ["GA"]),
                ("morgan lee", ["GA", "TX"]),
                ("sam carter", ["GA"]),
            ]

            # 3. Verify candidate drops out-of-state and state-less officials as person_name.
            cur.execute(
                "SELECT term, name_allowed_as, drop_reason FROM tmp_int_trending_term__candidate "
                "WHERE term IN ('sam carter', 'mayor sam carter', 'riley quinn', "
                "'dana brooks', 'mayor dana brooks', 'morgan lee', 'martin luther king') "
                "ORDER BY term"
            )
            cand = {row[0]: (row[1], row[2]) for row in cur.fetchall()}
            assert cand["sam carter"] == (None, "person_name")
            assert cand["mayor sam carter"] == (None, "person_name")
            assert cand["riley quinn"] == (None, "person_name")
            assert cand["dana brooks"] == ("public_official", None)
            assert cand["mayor dana brooks"] == ("public_official", None)
            assert cand["morgan lee"] == ("public_official", None)
            assert cand["martin luther king"] == ("public_figure", None)

            # 4. Verify trending_term restricts public_official terms to states where the official serves,
            #    while public_figure terms still surface in every state.
            cur.execute(
                "SELECT term, term_key FROM tmp_int_trending_term__candidate "
                "WHERE term IN ('morgan lee', 'martin luther king')"
            )
            keys = dict(cur.fetchall())
            cur.executemany(
                "INSERT INTO tmp_int_trending_term__jurisdiction_year VALUES (%s,%s,%s,%s,%s,%s)",
                [
                    # morgan lee: official in GA only, but said in both GA (3 meetings) and TX (5 meetings)
                    (keys["morgan lee"], "GA", "ga_city_0", 2026, 2, "2026-06-01"),
                    (keys["morgan lee"], "GA", "ga_city_1", 2026, 1, "2026-06-01"),
                    (keys["morgan lee"], "TX", "tx_city_0", 2026, 3, "2026-06-01"),
                    (keys["morgan lee"], "TX", "tx_city_1", 2026, 2, "2026-06-01"),
                    # martin luther king: public_figure, said in GA and TX
                    (keys["martin luther king"], "GA", "ga_city_0", 2026, 2, "2026-06-01"),
                    (keys["martin luther king"], "GA", "ga_city_1", 2026, 1, "2026-06-01"),
                    (keys["martin luther king"], "TX", "tx_city_0", 2026, 2, "2026-06-01"),
                    (keys["martin luther king"], "TX", "tx_city_1", 2026, 1, "2026-06-01"),
                ],
            )
            cur.execute(f"CREATE TEMP TABLE tmp_trending_term AS {mart_sql}")
            cur.execute(
                "SELECT term, scope_code, meetings_b FROM tmp_trending_term "
                "WHERE term IN ('morgan lee', 'martin luther king') ORDER BY term, scope_code"
            )
            mart_rows = cur.fetchall()
            # morgan lee must NOT appear in TX, and US count must include only GA (3), never TX (+5).
            assert mart_rows == [
                ("martin luther king", "GA", 3),
                ("martin luther king", "TX", 3),
                ("martin luther king", "US", 6),
                ("morgan lee", "GA", 3),
                ("morgan lee", "US", 3),
            ]
    finally:
        conn.close()
