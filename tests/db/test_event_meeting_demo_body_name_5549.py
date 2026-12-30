"""#5549: a leftover "Tuscaloosa" demo label is cleared from ``event_meeting.body_name``, on stored rows too.

Renders and runs the real dbt SQL against a TEMP table on ``seeded_db``:
- ``dbt_project/macros/clear_demo_body_name.sql``, the last post_hook of ``event_meeting``
- ``dbt_project/tests/assert_event_meeting_jurisdiction_not_tuscaloosa_demo.sql``
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
MACRO_SQL = DBT / "macros/clear_demo_body_name.sql"
MODEL_SQL = DBT / "models/marts/event_meeting.sql"
LABEL_TEST_SQL = DBT / "tests/assert_event_meeting_jurisdiction_not_tuscaloosa_demo.sql"

# id -> (body_name, place, city, body_name served)
CASES = {
    1: ("City of Tuscaloosa", "Mobile", "Mobile", None),
    2: ("Tuscaloosa City Council", "Port Angeles", None, None),
    3: ("City of Tuscaloosa", None, None, None),
    # Tuscaloosa's own meetings, by the place or by the city.
    4: ("Tuscaloosa City Council", "Tuscaloosa", "Tuscaloosa", "Tuscaloosa City Council"),
    5: ("TUSCALOOSA County Commission", "tuscaloosa county", None, "TUSCALOOSA County Commission"),
    6: ("Tuscaloosa Planning Commission", None, "Tuscaloosa", "Tuscaloosa Planning Commission"),
    # Another body listed under its county keeps its name (as meeting 27274 does).
    7: ("Testville City Commission", "Sample County", None, "Testville City Commission"),
    8: (None, "Mobile", "Mobile", None),
}


def _run_hook(cur) -> None:
    env = jinja2.Environment()
    module = env.from_string(MACRO_SQL.read_text("utf-8")).make_module({"this": "tmp_event_meeting"})
    cur.execute(str(module.clear_demo_body_name()))


def _wrong_labels(cur) -> set[int]:
    sql = jinja2.Environment().from_string(LABEL_TEST_SQL.read_text("utf-8")).render(ref=lambda name: f"tmp_{name}")
    cur.execute(sql)
    return {row[0] for row in cur.fetchall()}


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as c:
            c.execute(
                "CREATE TEMP TABLE tmp_event_meeting (event_meeting_id integer, video_id text, body_name text, "
                "jurisdiction text, jurisdiction_name varchar(200), city varchar(100))"
            )
            c.executemany(
                "INSERT INTO tmp_event_meeting VALUES (%s, 'v', %s, NULL, %s, %s)",
                [(i, body, place, city) for i, (body, place, city, _) in CASES.items()],
            )
            yield c
    finally:
        conn.close()


def test_only_the_wrong_label_is_cleared(cur) -> None:
    for _ in range(2):  # running it again changes nothing more
        _run_hook(cur)
        cur.execute("SELECT event_meeting_id, body_name FROM tmp_event_meeting")
        assert dict(cur.fetchall()) == {i: served for i, (*_, served) in CASES.items()}


def test_the_dbt_test_finds_the_wrong_labels_until_they_are_cleared(cur) -> None:
    assert _wrong_labels(cur) == {1, 2, 3}
    _run_hook(cur)
    assert _wrong_labels(cur) == set()


def test_the_clean_up_runs_after_the_hook_that_copies_body_name() -> None:
    config = MODEL_SQL.read_text("utf-8").split("}}\n-- depends_on", 1)[0]
    hooks = re.findall(r"\{\{ (\w+)\(\) \}\}", config)
    assert hooks.index("clear_demo_body_name") > hooks.index("refresh_meeting_to_best_model")
