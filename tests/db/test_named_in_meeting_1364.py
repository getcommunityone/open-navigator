"""topic_passage and int_topic_organization__named_in_meeting (#1364), run on a throwaway Postgres.

The passage windows of the last 12 months, and the nonprofits named in them: matched by the whole name, in the meeting's
city, with addresses masked and first-person passages on the sensitive topics left out.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
PASSAGE_SQL = DBT / "models/marts/topic_passage.sql"
CANDIDATE_SQL = DBT / "models/intermediate/int_topic_organization__name_candidate.sql"
MATCH_SQL = DBT / "models/intermediate/int_topic_organization__named_in_meeting.sql"


def _macros() -> dict:
    """The macros the match uses, from their own files."""
    env = jinja2.Environment()
    names = env.from_string((DBT / "macros/redact_person_names.sql").read_text(encoding="utf-8")).module
    topics = env.from_string((DBT / "macros/sensitive_topic_evidence.sql").read_text(encoding="utf-8")).module
    return {"redact_person_names": names.redact_person_names, "sensitive_topic_ids": topics.sensitive_topic_ids}


def _render(path: Path, incremental: bool = False) -> str:
    raw = path.read_text(encoding="utf-8")
    sets = "".join(line + "\n" for line in raw.splitlines() if line.startswith("{%- set common_share"))
    raw = sets + raw[raw.index("/*"):]  # after the config block
    return jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}",
        var=lambda name, default=None: default,
        is_incremental=lambda: incremental,
        this="tmp_topic_passage",
        **_macros(),
    )


SETUP = """
CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, keyword_stats jsonb, source text);
INSERT INTO tmp_civicsearch_topic VALUES
    (1, '["gun violence", "firearms"]', 'curated'), (100013, '["domestic violence"]', 'curated');
CREATE TEMP TABLE tmp_topic_transcript_link (
    topic_id integer, video_id text, state_code text, state text, city text, event_date date, video_url text,
    jurisdiction_name text, evidence_passage text
);
CREATE TEMP TABLE tmp_event_documents (
    video_id text, document_type text, content text, content_length integer, event_date date, state_code text, city text
);
CREATE TEMP TABLE tmp_mdm_organization (master_org_id text, state_code text, city_norm text, org_name text);
CREATE TEMP TABLE tmp_mdm_organization_nonprofit (master_org_id text);
CREATE TEMP TABLE tmp_int_topic_organization__rule_match (topic_id integer, master_org_id text);
"""


def _meeting(cur, video_id: str, topic_id: int, text: str, days_ago: int = 30, evidence: str | None = None) -> None:
    cur.execute(
        "INSERT INTO tmp_topic_transcript_link VALUES (%s, %s, 'AL', 'Alabama', 'Mobile', current_date - %s, NULL, 'Mobile', %s)",
        (topic_id, video_id, days_ago, evidence),
    )
    cur.execute(
        "INSERT INTO tmp_event_documents VALUES (%s, 'transcript', %s, length(%s), current_date - %s, 'AL', 'Mobile')",
        (video_id, text, text, days_ago),
    )


def _org(cur, org_id: str, name: str, city: str = "mobile", state: str = "AL") -> None:
    cur.execute("INSERT INTO tmp_mdm_organization VALUES (%s, %s, %s, %s)", (org_id, state, city, name))
    cur.execute("INSERT INTO tmp_mdm_organization_nonprofit VALUES (%s)", (org_id,))


def _match(cur) -> dict[tuple[int, str], tuple[str, str]]:
    cur.execute(f"CREATE TEMP TABLE tmp_topic_passage AS {_render(PASSAGE_SQL)}")
    cur.execute(f"CREATE TEMP TABLE tmp_int_topic_organization__name_candidate AS {_render(CANDIDATE_SQL)}")
    cur.execute(_render(MATCH_SQL))
    return {(r[0], r[1]): (r[3], r[2]) for r in cur.fetchall()}


@pytest.mark.db
def test_a_window_is_cut_around_every_hit_of_the_last_year(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            left, right = "a " * 100, " z" * 100
            _meeting(cur, "v_new", 1, f"{left}Gun  Violence{right}{left}firearms{right}")
            _meeting(cur, "v_start", 1, "firearms first and nothing else")
            _meeting(cur, "v_old", 1, "talk of gun violence", days_ago=500)
            _meeting(cur, "v_miss", 1, "roads and sewers")
            cur.execute(f"CREATE TEMP TABLE tmp_topic_passage AS {_render(PASSAGE_SQL)}")
            cur.execute("SELECT video_id, passage_no, passage_text FROM tmp_topic_passage ORDER BY 1, 2")
            rows = cur.fetchall()
            assert [(v, n) for v, n, _ in rows] == [("v_new", 1), ("v_new", 2), ("v_start", 1)]
            assert "a Gun Violence z" in rows[0][2] and "a firearms z" in rows[1][2]
            assert all(len(text) <= 270 for *_, text in rows)
            # The next run cuts nothing it already holds.
            cur.execute(_render(PASSAGE_SQL, incremental=True))
            assert cur.fetchall() == []
    finally:
        conn.close()


@pytest.mark.db
def test_a_nonprofit_is_matched_by_its_whole_name_in_its_own_city(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            _meeting(cur, "v1", 1, "funds for Penelope Harbor Alliance to answer gun violence, says the clerk")
            _meeting(cur, "v2", 1, "nothing here", days_ago=900, evidence="<mark>firearms</mark> class by Bayside Safety League")
            _meeting(cur, "v3", 1, "gun violence near the refuge, a cedar tree and a network")
            _org(cur, "o_named", "Penelope Harbor Alliance Inc")
            _org(cur, "o_older", "Bayside Safety League")  # only in an older meeting's stored evidence passage
            _org(cur, "o_scattered", "Cedar Refuge Network")  # its words are all said, never as a name
            _org(cur, "o_away", "Bayside Safety League of Huntsville", city="huntsville")
            _org(cur, "o_twin", "Clerk Answer Funds Office")
            _org(cur, "o_twin2", "Clerk Answer Funds Office", city="selma")
            found = _match(cur)
            assert set(found) == {(1, "o_named"), (1, "o_older")}
            assert found[(1, "o_named")][0] == "v1"
            assert "<mark>Penelope Harbor Alliance</mark>" in found[(1, "o_named")][1]
            assert "<mark>gun violence</mark>" in found[(1, "o_named")][1]
    finally:
        conn.close()


@pytest.mark.db
def test_addresses_are_masked_and_personal_stories_left_out(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            _meeting(cur, "v1", 1, "I run Penelope Harbor Alliance. I live at 58 Wall Creek Drive. We see gun violence")
            _meeting(cur, "v2", 100013, "the shelter at Bayside Safety League helped me after domestic violence")
            _meeting(cur, "v3", 100013, "a contract with Cedar Refuge Network for domestic violence services")
            _org(cur, "o1", "Penelope Harbor Alliance")
            _org(cur, "o2", "Bayside Safety League")
            _org(cur, "o3", "Cedar Refuge Network")
            found = _match(cur)
            assert set(found) == {(1, "o1"), (100013, "o3")}
            assert "Wall Creek" not in found[(1, "o1")][1] and "(address removed)" in found[(1, "o1")][1]
    finally:
        conn.close()
