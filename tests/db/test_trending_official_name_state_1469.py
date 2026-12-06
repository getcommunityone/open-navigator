"""#1469: tie the public-official name exception in trending terms to the official's state_code.

Renders and executes the real dbt SQL and macro across the entire trending-terms pipeline:
- ``dbt_project/macros/trending_official_state_match.sql``
- ``int_trending_term__official_name.sql``
- ``int_trending_term__sample_term.sql``
- ``int_trending_term__candidate.sql``
- ``int_trending_term__jurisdiction_year.sql``
- ``int_trending_term__hot.sql``
- ``trending_term.sql``
- ``trending_term_evidence.sql``
against throwaway TEMP tables on ``seeded_db`` so out-of-state official names are proven to be dropped as
``person_name`` and cannot leak into another state's counts, heat scores, or evidence excerpts.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACRO_SQL = REPO_ROOT / "dbt_project/macros/trending_official_state_match.sql"
OFFICIAL_NAME_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__official_name.sql"
SAMPLE_TERM_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__sample_term.sql"
CANDIDATE_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__candidate.sql"
JY_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__jurisdiction_year.sql"
HOT_SQL = REPO_ROOT / "dbt_project/models/intermediate/trending_terms/int_trending_term__hot.sql"
TRENDING_TERM_SQL = REPO_ROOT / "dbt_project/models/marts/trending_term.sql"
EVIDENCE_SQL = REPO_ROOT / "dbt_project/models/marts/trending_term_evidence.sql"


def _render(path: Path, vars_override: dict | None = None) -> str:
    overrides = vars_override or {}
    env = jinja2.Environment()
    ctx = {
        "config": lambda **_kwargs: "",
        "ref": lambda name: f"tmp_{name}",
        "var": lambda name, default=None: overrides.get(name, default),
        "redact_person_names": lambda col: col,
    }
    # Load the real dbt macro so the test executes its exact SQL predicate.
    macro_mod = env.from_string(MACRO_SQL.read_text(encoding="utf-8")).make_module(ctx)
    ctx["trending_official_state_match"] = macro_mod.trending_official_state_match
    return env.from_string(path.read_text(encoding="utf-8")).render(**ctx)


@pytest.mark.db
def test_official_name_exception_requires_matching_state(seeded_db: str) -> None:
    """Out-of-state official names drop as person_name; multi-state names stay scoped across counts, heat, and evidence."""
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
    jy_sql = _render(JY_SQL)
    hot_sql = _render(
        HOT_SQL,
        {
            "trending_year_b": 2026,
            "trending_min_meetings_b": 2,
            "trending_hot_min_speakers": 1,
            "trending_hot_min_meetings": 1,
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
    evidence_sql = _render(
        EVIDENCE_SQL,
        {
            "trending_evidence_rank": 20,
            "trending_evidence_national": 5,
            "trending_evidence_state": 1,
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
                    jurisdiction_name text,
                    has_turns boolean,
                    counted boolean
                );
                CREATE TEMP TABLE tmp_int_meeting_comment__flags (
                    video_id text,
                    comment_index int,
                    comment_segment_id text,
                    comment_text text,
                    start_seconds numeric,
                    is_public_comment boolean,
                    possible_minor boolean
                );
                CREATE TEMP TABLE tmp_int_meeting_comment__turns (
                    meeting_speaker_id text,
                    video_id text,
                    comment_segment_id text
                );
                CREATE TEMP TABLE tmp_meeting_speaker_position (
                    meeting_speaker_id text,
                    heat int
                );
                CREATE TEMP TABLE tmp_meeting_comment (
                    meeting_comment_id text,
                    speaker_display_name text
                );
                CREATE TEMP TABLE tmp_topic_meeting_lean (
                    video_id text,
                    public_lean text,
                    officials_sided_against_public boolean
                );
                CREATE TEMP TABLE tmp_data_center_meeting_lean (
                    video_id text,
                    public_lean text,
                    officials_sided_against_public boolean
                );
                CREATE TEMP TABLE tmp_event_documents (
                    event_document_id text,
                    video_id text,
                    document_type text,
                    event_title text,
                    video_url text,
                    content text,
                    content_length int,
                    content_tsv tsvector
                );
                CREATE TEMP TABLE tmp_trending_term_excluded (term text, match text);
                CREATE TEMP TABLE tmp_trending_term_common_word (term text);
                CREATE TEMP TABLE tmp_trending_term_public_figure (term text);
                CREATE TEMP TABLE tmp_trending_term_sensitive (term text, category text);
                CREATE TEMP TABLE tmp_int_trending_term__name_lexicon (
                    word text, n_given int, n_surname int
                );
                CREATE TEMP TABLE tmp_jurisdictions (name text, population int);
                """
            )

            # Officials roster:
            # - Sam Carter serves ONLY in WA (must NOT unlock GA meetings saying "sam carter")
            # - Dana Brooks serves in GA and AL (unlocks GA meetings saying "dana brooks" and "mayor dana brooks", NOT TX)
            # - Morgan Lee serves ONLY in GA (unlocks GA, NOT TX, even if said in both states)
            # - Riley Quinn has NULL/blank state_code (must NOT unlock any state)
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
            # recorded >= 20 floor passes for both states. TX 2026 meetings are dated NEWER (2026-09-01)
            # than GA 2026 meetings (2026-06-01) so an unguarded national top-5 evidence query would pick TX first.
            meetings = []
            comments = []
            turns = []
            positions = []
            docs = []
            for idx in range(25):
                for year, suffix in ((2025, "a"), (2026, "b")):
                    ga_vid = f"ga_{suffix}_{idx:02d}"
                    tx_vid = f"tx_{suffix}_{idx:02d}"
                    ga_jur = f"ga_city_{idx % 4}"
                    tx_jur = f"tx_city_{idx % 4}"
                    ga_date = f"{year}-06-01"
                    tx_date = f"{year}-09-01"
                    meetings.append((ga_vid, ga_date, year, "GA", "Georgia", ga_jur, f"GA City {idx % 4}", True, True))
                    meetings.append((tx_vid, tx_date, year, "TX", "Texas", tx_jur, f"TX City {idx % 4}", True, True))
                    if year == 2026 and idx < 4:
                        ga_txt = (
                            "sam carter and mayor sam carter spoke alongside dana brooks and mayor dana brooks "
                            "and morgan lee and riley quinn and martin luther king"
                        )
                        tx_txt = (
                            "morgan lee and mayor dana brooks and martin luther king spoke about zoning reform"
                        )
                        ga_seg = f"seg_{ga_vid}"
                        tx_seg = f"seg_{tx_vid}"
                        comments.append((ga_vid, 1, ga_seg, ga_txt, 10.0, True, False))
                        comments.append((tx_vid, 1, tx_seg, tx_txt, 10.0, True, False))
                        turns.append((f"spk_{ga_vid}", ga_vid, ga_seg))
                        turns.append((f"spk_{tx_vid}", tx_vid, tx_seg))
                        # Only 1 GA speaker is hot, while ALL 4 TX speakers are hot — hot_speakers for morgan lee
                        # must be 1 (GA only), never 5 (GA + TX).
                        positions.append((f"spk_{ga_vid}", 5 if idx == 0 else 1))
                        positions.append((f"spk_{tx_vid}", 5))
                        docs.append((f"doc_{ga_vid}", ga_vid, "transcript", "GA Council", f"https://youtu.be/{ga_vid}", ga_txt, len(ga_txt)))
                        docs.append((f"doc_{tx_vid}", tx_vid, "transcript", "TX Council", f"https://youtu.be/{tx_vid}", tx_txt, len(tx_txt)))
                    elif year == 2026:
                        comments.append((ga_vid, 1, f"seg_{ga_vid}", "sidewalk repair budget", 5.0, True, False))
                        comments.append((tx_vid, 1, f"seg_{tx_vid}", "stormwater drainage budget", 5.0, True, False))

            # Add one counted meeting with NULL state_code saying morgan lee to ensure NULL states fail closed.
            meetings.append(("null_b_00", "2026-10-01", 2026, None, None, "unknown_city", "Unknown", False, True))
            docs.append(("doc_null_b_00", "null_b_00", "transcript", "Unknown Council", "https://youtu.be/null_b_00", "morgan lee spoke", 16))

            cur.executemany(
                "INSERT INTO tmp_int_trending_term__meeting VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                meetings,
            )
            cur.executemany(
                "INSERT INTO tmp_int_meeting_comment__flags VALUES (%s,%s,%s,%s,%s,%s,%s)",
                comments,
            )
            cur.executemany("INSERT INTO tmp_int_meeting_comment__turns VALUES (%s,%s,%s)", turns)
            cur.executemany("INSERT INTO tmp_meeting_speaker_position VALUES (%s,%s)", positions)
            cur.executemany(
                "INSERT INTO tmp_event_documents VALUES (%s,%s,%s,%s,%s,%s,%s, to_tsvector('english', %s))",
                [(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[5]) for d in docs],
            )

            # Build intermediate tables using the real rendered dbt SQL.
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__official_name AS {official_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__sample_term AS {sample_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__candidate AS {candidate_sql}")

            # 1. Verify official_name grain is (name_key, state_code) and drops null/blank states.
            cur.execute("SELECT name_key, state_code FROM tmp_int_trending_term__official_name ORDER BY 1, 2")
            assert cur.fetchall() == [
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
                ("dana brooks", ["GA", "TX"]),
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

            # 4. Verify int_trending_term__jurisdiction_year excludes TX & NULL-state meetings for GA-only officials,
            #    for both 2-word ('morgan lee') and 3-word ('mayor dana brooks') phrases.
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__jurisdiction_year AS {jy_sql}")
            cur.execute(
                "SELECT c.term, jy.state_code, sum(jy.meetings)::int "
                "FROM tmp_int_trending_term__jurisdiction_year jy "
                "JOIN tmp_int_trending_term__candidate c ON c.term_key = jy.term_key "
                "WHERE c.term IN ('morgan lee', 'mayor dana brooks', 'martin luther king') "
                "GROUP BY 1, 2 ORDER BY 1, 2"
            )
            assert cur.fetchall() == [
                ("martin luther king", "GA", 4),
                ("martin luther king", "TX", 4),
                ("mayor dana brooks", "GA", 4),
                ("morgan lee", "GA", 4),
            ]

            # 5. Verify int_trending_term__hot ignores heated TX speakers for GA-only officials.
            cur.execute(f"CREATE TEMP TABLE tmp_int_trending_term__hot AS {hot_sql}")
            cur.execute(
                "SELECT c.term, h.hot_speakers, h.other_speakers "
                "FROM tmp_int_trending_term__hot h "
                "JOIN tmp_int_trending_term__candidate c ON c.term_key = h.term_key "
                "WHERE c.term IN ('morgan lee', 'mayor dana brooks', 'martin luther king') "
                "ORDER BY 1"
            )
            assert cur.fetchall() == [
                ("martin luther king", 5, 3),  # 1 GA hot + 4 TX hot, 3 GA non-hot
                ("mayor dana brooks", 1, 3),   # GA only (4 TX heated speakers excluded)
                ("morgan lee", 1, 3),          # GA only (4 TX heated speakers excluded)
            ]

            # 6. Verify defense-in-depth on trending_term AND trending_term_evidence even if unfiltered TX and
            #    NULL-state rows were present in int_trending_term__jurisdiction_year.
            cur.execute(
                "SELECT term, term_key FROM tmp_int_trending_term__candidate "
                "WHERE term IN ('morgan lee', 'mayor dana brooks', 'martin luther king')"
            )
            keys = dict(cur.fetchall())
            cur.executemany(
                "INSERT INTO tmp_int_trending_term__jurisdiction_year VALUES (%s,%s,%s,%s,%s,%s)",
                [
                    (keys["morgan lee"], "TX", "tx_city_0", 2026, 2, "2026-09-01"),
                    (keys["morgan lee"], None, "unknown_city", 2026, 1, "2026-10-01"),
                    (keys["mayor dana brooks"], "TX", "tx_city_0", 2026, 2, "2026-09-01"),
                ],
            )
            cur.execute(f"CREATE TEMP TABLE tmp_trending_term AS {mart_sql}")
            cur.execute(
                "SELECT term, scope_code, meetings_b FROM tmp_trending_term "
                "WHERE term IN ('morgan lee', 'mayor dana brooks', 'martin luther king') "
                "ORDER BY term, scope_code"
            )
            assert cur.fetchall() == [
                ("martin luther king", "GA", 4),
                ("martin luther king", "TX", 4),
                ("martin luther king", "US", 8),
                ("mayor dana brooks", "GA", 4),
                ("mayor dana brooks", "US", 4),
                ("morgan lee", "GA", 4),
                ("morgan lee", "US", 4),
            ]

            cur.execute(f"CREATE TEMP TABLE tmp_trending_term_evidence AS {evidence_sql}")
            cur.execute(
                "SELECT c.term, array_agg(DISTINCT e.state_code ORDER BY e.state_code) "
                "FROM tmp_trending_term_evidence e "
                "JOIN tmp_int_trending_term__candidate c ON c.term_key = e.term_key "
                "WHERE c.term IN ('morgan lee', 'mayor dana brooks', 'martin luther king') "
                "GROUP BY c.term ORDER BY c.term"
            )
            # Even though TX meetings are newer (2026-09-01 vs GA 2026-06-01), TX evidence must NEVER appear
            # for GA-only officials ('morgan lee', 'mayor dana brooks'), while public_figure keeps both GA and TX.
            assert cur.fetchall() == [
                ("martin luther king", ["GA", "TX"]),
                ("mayor dana brooks", ["GA"]),
                ("morgan lee", ["GA"]),
            ]
    finally:
        conn.close()
