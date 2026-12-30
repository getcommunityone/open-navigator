"""#2030: student-event videos stay out of outcome lists, timeline milestones, and precomputed count marts.

Executes real SQL on throwaway Postgres (``seeded_db``) for:
1. ``api.topic_actions.actions_sql`` (generic topic + data-centers) and ``api.routes.topic_outcomes.public_examples_sql``
2. ``api.routes.topic_timeline.milestones_sql`` (generic topic + data-centers)
3. Rendered dbt SQL for ``topic_meeting.sql`` / ``topic_meeting_year.sql``, ``topic_place_meeting.sql``, and
   ``int_browse_entity_transcripts.sql`` anti-joining ``student_event_video``.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

import asyncpg
import jinja2
import psycopg2
import pytest

from api.routes import topic_outcomes as to
from api.routes import topic_timeline as tt
from api.topic_actions import actions_sql

REPO_ROOT = Path(__file__).resolve().parents[2]
TOPIC_MEETING_YEAR_SQL = REPO_ROOT / "dbt_project/models/marts/topic_meeting_year.sql"
# #1292: topic_meeting_year aggregates topic_meeting, which holds the per-meeting rows and the exclusions.
TOPIC_MEETING_SQL = REPO_ROOT / "dbt_project/models/marts/topic_meeting.sql"
TOPIC_PLACE_MEETING_SQL = REPO_ROOT / "dbt_project/models/marts/topic_place_meeting.sql"
BROWSE_BRIDGE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_browse_entity_transcripts.sql"

_TEST_DB = "student_events_2030_test"


def _dsn_for_db(base_dsn: str, db_name: str) -> str:
    base, sep, query = base_dsn.partition("?")
    prefix = base.rsplit("/", 1)[0]
    return f"{prefix}/{db_name}{sep}{query}"


def _render(path: Path, *, incremental: bool = False) -> str:
    env = jinja2.Environment()
    return env.from_string(path.read_text(encoding="utf-8")).render(
        config=lambda **_kwargs: "",
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: incremental,
        this="tmp_tpm_existing",
    )


@pytest.mark.db
def test_outcome_and_timeline_lists_exclude_student_event_videos(seeded_db: str) -> None:
    """Real Postgres check: student-event videos with lean readings are excluded from outcome examples and milestones."""
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {_TEST_DB} WITH (FORCE)")
            cur.execute(f"CREATE DATABASE {_TEST_DB}")
    finally:
        admin.close()

    test_dsn = _dsn_for_db(seeded_db, _TEST_DB)
    try:
        async def run():
            conn = await asyncpg.connect(test_dsn, server_settings={"search_path": "public"})
            try:
                await conn.execute(
                    """
                    CREATE TABLE public.civicsearch_topic (topic_id int, query_id text, name text);
                    CREATE TABLE public.topic_meeting (
                        topic_id int, meeting_key text, video_id text, state_code text, state text,
                        jurisdiction_name text, meeting_date date
                    );
                    CREATE TABLE public.meeting_source_map (source_id text, meeting_key text);
                    CREATE TABLE public.proposition_meeting_reading (
                        topic_id int, video_id text, proposition_slug text, axis text, label text,
                        enough_evidence boolean, jurisdiction_id text, jurisdiction_name text, state_code text,
                        meeting_date date
                    );
                    CREATE TABLE public.topic_meeting_lean (
                        topic_id int, video_id text, outcome_group text, outcome text, outcome_p numeric,
                        excluded_no_item boolean
                    );
                    CREATE TABLE public.topic_transcript_link (
                        topic_id int, video_id text, event_title text, video_url text, evidence_passage text
                    );
                    CREATE TABLE public.data_center_meeting_lean (
                        video_id text, dc_outcome text, dc_outcome_p numeric, excluded_no_item boolean
                    );
                    CREATE TABLE public.data_center_meeting_mention (
                        video_id text, meeting_title text, video_url text
                    );
                    """
                )
                await conn.execute(
                    "INSERT INTO public.civicsearch_topic VALUES (100001, 'data-centers', 'Data centers'), "
                    "(100005, 'guns', 'Guns')"
                )
                # Generic topic: the newest row is a student event ("Academic Excellence Banquet"); the next three are
                # valid meetings, one with no title, so the example limit applies after the exclusion and an unlinked
                # meeting is kept. The title rule holds even if topic_meeting ever let such a video through.
                meetings = [
                    (100005, "v_banquet", "VA", "Virginia", "Hampton", date(2026, 5, 19)),
                    (100005, "v_boe_awards", "VA", "Virginia", "Hampton", date(2026, 4, 12)),
                    (100005, "v_council", "VA", "Virginia", "Hampton", date(2026, 3, 1)),
                    (100005, "v_unlinked", "VA", "Virginia", "Hampton", date(2026, 2, 1)),
                    # Data centers: the newest row is a graduation ceremony; the second is a real meeting.
                    (100001, "v_grad", "GA", "Georgia", "Pickens", date(2026, 5, 22)),
                    (100001, "v_dc_ok", "GA", "Georgia", "Pickens", date(2026, 4, 10)),
                ]
                await conn.executemany(
                    "INSERT INTO public.topic_meeting VALUES ($1,$2,$2,$3,$4,$5,$6)", meetings
                )
                guns = [m[1] for m in meetings if m[0] == 100005]
                await conn.executemany(
                    "INSERT INTO public.topic_meeting_lean VALUES (100005,$1,'advanced','advanced',0.9,false)",
                    [(v,) for v in guns],
                )
                await conn.executemany(
                    "INSERT INTO public.proposition_meeting_reading VALUES "
                    "(100005,$1,'guns.p1-gun-measure','public_presence','against_only',true,'j1','Hampton','VA',NULL)",
                    [(v,) for v in guns],
                )
                await conn.executemany(
                    "INSERT INTO public.topic_transcript_link VALUES ($1,$2,$3,$4)",
                    [
                        (100005, "v_banquet", "Hampton City Schools - Academic Excellence Banquet", "https://y/banq"),
                        (100005, "v_boe_awards", "BOE Regular Meeting & Gold Key Awards", "https://y/boe"),
                        (100005, "v_council", "City Council Regular Session", "https://y/coun"),
                    ],
                )
                await conn.executemany(
                    "INSERT INTO public.data_center_meeting_lean VALUES ($1,'approved',0.9,false)",
                    [("v_grad",), ("v_dc_ok",)],
                )
                await conn.executemany(
                    "INSERT INTO public.data_center_meeting_mention VALUES ($1,$2,$3)",
                    [
                        ("v_grad", "Pickens High School Graduation | May 22, 2026", "https://y/grad"),
                        ("v_dc_ok", "Pickens County Board of Commissioners Meeting", "https://y/dcok"),
                    ],
                )

                gen_actions = await conn.fetch(actions_sql(data_centers=False), 100005, None, None)
                gen_public = await conn.fetch(to.public_examples_sql(), 100005, None, None, "guns.p1-gun-measure")
                dc_actions = await conn.fetch(actions_sql(data_centers=True), 100001, None, None)

                gen_ms_sql, gen_ms_params = tt.milestones_sql("guns", tt.build_scope(None, None), 100005)
                gen_milestones = await conn.fetch(gen_ms_sql, *gen_ms_params)

                dc_ms_sql, dc_ms_params = tt.milestones_sql("data-centers", tt.build_scope(None, None))
                dc_milestones = await conn.fetch(dc_ms_sql, *dc_ms_params)

                return (
                    [r["video_id"] for r in gen_actions],
                    [r["video_id"] for r in gen_public],
                    [r["video_id"] for r in dc_actions],
                    [r["video_id"] for r in gen_milestones],
                    [r["video_id"] for r in dc_milestones],
                )
            finally:
                await conn.close()

        gen_act, gen_pub, dc_act, gen_ms, dc_ms = asyncio.run(run())
        assert gen_act == ["v_boe_awards", "v_council", "v_unlinked"]
        assert gen_pub == ["v_boe_awards", "v_council", "v_unlinked"]
        assert dc_act == ["v_dc_ok"]
        assert gen_ms == ["v_unlinked", "v_council", "v_boe_awards"]
        assert dc_ms == ["v_dc_ok"]
    finally:
        admin = psycopg2.connect(seeded_db)
        admin.autocommit = True
        try:
            with admin.cursor() as cur:
                cur.execute(f"DROP DATABASE IF EXISTS {_TEST_DB} WITH (FORCE)")
        finally:
            admin.close()


@pytest.mark.db
def test_count_marts_anti_join_student_event_video(seeded_db: str) -> None:
    """Rendered dbt SQL for topic_meeting_year, topic_place_meeting, and browse bridge excludes student_event_video."""
    tm_sql = _render(TOPIC_MEETING_SQL)
    tmy_sql = _render(TOPIC_MEETING_YEAR_SQL)
    tpm_sql = _render(TOPIC_PLACE_MEETING_SQL)
    browse_sql = _render(BROWSE_BRIDGE_SQL)

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_student_event_video (video_id text, reason text);
                CREATE TEMP TABLE tmp_civicsearch_topic (topic_id int, query_id text, name text);
                -- #5237: a data center meeting takes its reviewed state; with none it keeps its own
                CREATE TEMP TABLE tmp_int_recorded_meeting (video_id text, state_code text, state text);
                CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);
                CREATE TEMP TABLE tmp_data_center_meeting_mention (
                    video_id text, state_code text, state text, jurisdiction_name text, meeting_date date
                );
                -- #2997: topic_meeting_year leaves out data center meetings marked excluded_no_item
                CREATE TEMP TABLE tmp_data_center_meeting_lean (video_id text, excluded_no_item boolean);
                CREATE TEMP TABLE tmp_event_documents (
                    video_id text, document_type text, event_date date, state_code text, state text,
                    jurisdiction_name text, content_length int, content_tsv tsvector
                );
                CREATE TEMP TABLE tmp_int_transcript_keyword_topic (
                    topic_id int, topic_name text, video_id text, state_code text, jurisdiction_name text
                );
                CREATE TEMP TABLE tmp_int_transcript_keyword_cause (
                    cause_id text, cause_name text, video_id text, state_code text, jurisdiction_name text
                );
                CREATE TEMP TABLE tmp_topic_transcript_link (topic_id int, video_id text, state_code text);
                CREATE TEMP TABLE tmp_event_youtube_with_jurisdiction (video_id text, jurisdiction_id text);
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, state_code text, state_name text, name text, display_name text,
                    jurisdiction_type text, geoid text, latitude double precision, longitude double precision
                );
                CREATE TEMP TABLE tmp_topic_meeting_lean (
                    topic_id int, video_id text, public_lean text, public_lean_p numeric,
                    public_against boolean, public_for boolean, officials_sided_against_public boolean
                );
                CREATE TEMP TABLE tmp_stg_civicsearch__snippet (topic_id int, vid_id text);
                CREATE TEMP TABLE tmp_policy_question (question_id text, canonical_text text);
                CREATE TEMP TABLE tmp_question_instance (question_id text, source_type text, source_id text);
                CREATE TEMP TABLE tmp_event_decision (event_decision_id text, legacy_event_id text);
                CREATE TEMP TABLE tmp_event_meeting (
                    legacy_event_id text, video_id text, state_code text, jurisdiction_name text
                );
                CREATE TEMP TABLE tmp_viral_meeting_signal (
                    video_id text, state_code text, jurisdiction_name text
                );
                -- #3218: one meeting, one count; every copy carries its meeting_key.
                CREATE TEMP TABLE tmp_meeting_source_map (
                    source_id text, meeting_key text, meeting_date date, state_code text, state text,
                    jurisdiction_name text
                );
                """
            )
            cur.execute("INSERT INTO tmp_student_event_video VALUES ('v_student', 'title says a student event: banquet')")
            cur.execute(
                "INSERT INTO tmp_civicsearch_topic VALUES "
                "(100001, 'data-centers', 'Data centers'), (100002, 'water-fluoridation', 'Water fluoridation')"
            )
            cur.executemany(
                "INSERT INTO tmp_data_center_meeting_mention VALUES (%s,%s,%s,%s,%s)",
                [
                    ("v_student", "GA", "Georgia", "Atlanta", date(2026, 5, 1)),
                    ("v_real", "GA", "Georgia", "Atlanta", date(2026, 5, 2)),
                ],
            )
            cur.executemany(
                "INSERT INTO tmp_event_documents VALUES (%s,'transcript',%s,'GA','Georgia','Atlanta',100,to_tsvector('english','water'))",
                [
                    ("v_student", date(2026, 5, 1)),
                    ("v_real", date(2026, 5, 2)),
                ],
            )
            cur.executemany(
                "INSERT INTO tmp_int_transcript_keyword_topic VALUES (100002,'Water fluoridation',%s,'GA','Atlanta')",
                [("v_student",), ("v_real",)],
            )
            cur.executemany(
                "INSERT INTO tmp_topic_transcript_link VALUES (100002,%s,'GA')",
                [("v_student",), ("v_real",)],
            )
            cur.executemany(
                "INSERT INTO tmp_event_youtube_with_jurisdiction VALUES (%s,'atlanta_1304000')",
                [("v_student",), ("v_real",)],
            )
            cur.execute(
                "INSERT INTO tmp_jurisdictions VALUES "
                "('atlanta_1304000','GA','Georgia','Atlanta','Atlanta','city','1304000',33.75,-84.39)"
            )

            # #2559: topic_meeting_year joins the per-meeting mention counts; none counted here, so its mentions are null.
            cur.execute(
                "CREATE TEMP TABLE tmp_int_transcript_keyword_topic_mentions "
                "(video_id text, topic_id text, n_mentions integer)"
            )

            # 1. topic_meeting_year: both DC and generic topics count only v_real (1 each, not 2).
            cur.execute(f"CREATE TEMP TABLE tmp_topic_meeting AS {tm_sql}")
            cur.execute("SELECT topic_id, video_id FROM tmp_topic_meeting ORDER BY topic_id")
            assert cur.fetchall() == [(100001, "v_real"), (100002, "v_real")]
            cur.execute(f"CREATE TEMP TABLE tmp_tmy AS {tmy_sql}")
            cur.execute("SELECT topic_id, meetings FROM tmp_tmy ORDER BY topic_id")
            assert cur.fetchall() == [(100001, 1), (100002, 1)]

            # 2. topic_place_meeting (#3178): aligns with topic_meeting_year (counts both DC and generic, v_real only).
            cur.execute(f"CREATE TEMP TABLE tmp_tpm AS {tpm_sql}")
            cur.execute("SELECT topic_id, meetings FROM tmp_tpm ORDER BY topic_id")
            assert cur.fetchall() == [(100001, 1), (100002, 1)]

            # 3. int_browse_entity_transcripts: excludes v_student across place and topic legs.
            cur.execute(f"CREATE TEMP TABLE tmp_browse AS {browse_sql}")
            cur.execute("SELECT DISTINCT video_id FROM tmp_browse ORDER BY video_id")
            assert cur.fetchall() == [("v_real",)]

            # 4. #3218: an Open Publica copy of the student event (same meeting_key) is left out too.
            cur.execute(
                "INSERT INTO tmp_data_center_meeting_mention VALUES "
                "('openpublica:op_student','GA','Georgia','Atlanta','2026-05-01')"
            )
            cur.execute(
                "INSERT INTO tmp_meeting_source_map VALUES "
                "('openpublica:op_student','v_student','2026-05-01','GA','Georgia','Atlanta')"
            )
            cur.execute("DROP TABLE tmp_topic_meeting")
            cur.execute(f"CREATE TEMP TABLE tmp_topic_meeting AS {tm_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_tmy_copy AS {tmy_sql}")
            cur.execute("SELECT topic_id, meetings FROM tmp_tmy_copy WHERE topic_id = 100001")
            assert cur.fetchall() == [(100001, 1)]
    finally:
        conn.close()
