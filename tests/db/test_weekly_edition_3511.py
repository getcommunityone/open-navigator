"""#3511: weekly editions are append-only, roll up to the county, and put late records in the next edition.

Renders and executes the real dbt SQL of ``weekly_edition`` and ``weekly_edition_item`` against TEMP tables on
``seeded_db``: a first build (not incremental), then a second run (incremental, ``this`` = the stored tables) after a
new week, a late meeting and a late analysis arrive. Checks:
- a published edition and its lines are not rewritten;
- the late meeting, and the decisions of a meeting that was published as still being analysed, go to the next
  edition's ``analysed_since``; a decision of a meeting already analysed when published does not;
- the county roll-up holds its town's lines, naming the town, with the county's own lines first;
- a quiet week has an edition with ``is_quiet`` and no meeting lines;
- only the top 10 decisions of a week get a line, and a record with no link gets none.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
EDITION_SQL = REPO_ROOT / "dbt_project/models/marts/weekly_edition.sql"
ITEM_SQL = REPO_ROOT / "dbt_project/models/marts/weekly_edition_item.sql"

TOWN, COUNTY, CITY = "north_reading_2501748955", "middlesex_25017", "lowell_2537000"
W1, W2, W3 = "2026-11-16", "2026-11-23", "2026-11-30"
URL = "https://www.youtube.com/watch?v=abcdefghijk"


def _render(path: Path, *, incremental: bool, started: str, this: str) -> str:
    env = jinja2.Environment()
    ctx = {
        "config": lambda **_kwargs: "",
        "ref": lambda name: f"tmp_{name}",
        "var": lambda _name, default=None: default,
        "is_incremental": lambda: incremental,
        "run_started_at": started,
        "this": this,
        "execute": False,
    }
    return env.from_string(path.read_text(encoding="utf-8")).render(**ctx)


def _source(kind, sid, jid, week, *, key=None, url=URL, decision_count=None, rank=None, score=None, title=None):
    return (kind, sid, jid, week, key, title or f"{kind} {sid}", url, decision_count, rank, score)


SOURCE_DDL = """
CREATE TEMP TABLE tmp_int_weekly_edition__source (
    source_kind text, source_id text, jurisdiction_id text, week_start date, meeting_key text, title text,
    source_url text, decision_count integer, decision_rank integer, sort_score double precision,
    summary text, start_seconds integer, occurred_on date, body_name text, outcome text, votes_yes integer,
    votes_no integer, meeting_count integer, weekly_edition_source_id text
)
"""


def _insert_sources(cur, rows) -> None:
    cur.executemany(
        "INSERT INTO tmp_int_weekly_edition__source (source_kind, source_id, jurisdiction_id, week_start, meeting_key,"
        " title, source_url, decision_count, decision_rank, sort_score, occurred_on, meeting_count)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::date, 1)",
        [r + (r[3],) for r in rows],
    )


def _items(cur, jid, week, section=None):
    sql = (
        "SELECT section, source_id, from_jurisdiction_id, rank_in_section FROM tmp_weekly_edition_item"
        " WHERE jurisdiction_id = %s AND week_start = %s"
    )
    args: list = [jid, week]
    if section:
        sql += " AND section = %s"
        args.append(section)
    cur.execute(sql + " ORDER BY section, rank_in_section", args)
    return cur.fetchall()


@pytest.mark.db
def test_weekly_edition_append_rollup_and_late_analysis(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_jurisdictions (jurisdiction_id text, name text, display_name text);
                INSERT INTO tmp_jurisdictions VALUES
                    ('north_reading_2501748955', 'North Reading', 'North Reading'),
                    ('middlesex_25017', 'Middlesex County', 'Middlesex County'),
                    ('lowell_2537000', 'Lowell', 'Lowell');
                CREATE TEMP TABLE tmp_int_weekly_edition__member (edition_jurisdiction_id text, member_jurisdiction_id text);
                INSERT INTO tmp_int_weekly_edition__member VALUES
                    ('north_reading_2501748955', 'north_reading_2501748955'),
                    ('lowell_2537000', 'lowell_2537000'),
                    ('middlesex_25017', 'middlesex_25017'),
                    ('middlesex_25017', 'north_reading_2501748955'),
                    ('middlesex_25017', 'lowell_2537000');
                CREATE TEMP TABLE tmp_int_weekly_edition__spine (
                    jurisdiction_id text, week_start date, edition_kind text, display_name text);
                """
            )
            cur.execute(SOURCE_DDL)
            spine = [(TOWN, "place", "North Reading, Massachusetts"), (CITY, "place", "Lowell, Massachusetts"),
                     (COUNTY, "county_rollup", "Middlesex County, Massachusetts")]
            for week in (W1, W2):
                cur.executemany(
                    "INSERT INTO tmp_int_weekly_edition__spine VALUES (%s, %s, %s, %s)",
                    [(j, week, k, n) for j, k, n in spine],
                )
            decisions_w1 = [
                _source("decision", f"d{i:02d}", TOWN, W1, key="m-analysed", rank=i, score=100 - i) for i in range(1, 13)
            ]
            _insert_sources(cur, [
                # Week 1: the town meets twice, one analysed (12 decisions, only 10 shown), one still being analysed.
                _source("meeting", "m-analysed", TOWN, W1, key="m-analysed", decision_count=12),
                _source("meeting", "m-pending", TOWN, W1, key="m-pending", decision_count=None),
                _source("meeting", "m-nolink", TOWN, W1, key="m-nolink", decision_count=0, url=None),
                *decisions_w1,
                _source("meeting", "m-county", COUNTY, W1, key="m-county", decision_count=0),
                # Week 2 is quiet everywhere.
            ])

            # First build: every edition there is, from the data as it stands.
            cur.execute(
                "CREATE TEMP TABLE tmp_weekly_edition AS "
                + _render(EDITION_SQL, incremental=False, started="2026-11-30T12:00:00+00:00", this="tmp_weekly_edition")
            )
            cur.execute(
                "CREATE TEMP TABLE tmp_weekly_edition_item AS "
                + _render(ITEM_SQL, incremental=False, started="2026-11-30T12:00:00+00:00", this="tmp_weekly_edition_item")
            )
            cur.execute("SELECT count(*) FROM tmp_weekly_edition")
            assert cur.fetchone()[0] == 6
            cur.execute(
                "SELECT meeting_count, decision_count, pending_analysis_count, is_quiet FROM tmp_weekly_edition"
                " WHERE jurisdiction_id = %s AND week_start = %s",
                (TOWN, W1),
            )
            assert cur.fetchone() == (3, 12, 1, False)
            town_w1 = _items(cur, TOWN, W1)
            assert [r[1] for r in town_w1 if r[0] == "decisions"] == [f"d{i:02d}" for i in range(1, 11)]
            assert sorted(r[1] for r in town_w1 if r[0] == "meetings") == ["m-analysed", "m-pending"]  # no link, no line
            # The roll-up holds the county's own line first, then the town's, naming the town.
            rollup_meetings = _items(cur, COUNTY, W1, "meetings")
            assert [(r[1], r[2]) for r in rollup_meetings] == [
                ("m-county", COUNTY), ("m-analysed", TOWN), ("m-pending", TOWN),
            ]
            cur.execute(
                "SELECT meeting_count FROM tmp_weekly_edition WHERE jurisdiction_id = %s AND week_start = %s", (COUNTY, W1)
            )
            assert cur.fetchone()[0] == 4
            # A quiet week: an edition, quiet, with no meeting lines.
            cur.execute("SELECT is_quiet FROM tmp_weekly_edition WHERE jurisdiction_id = %s AND week_start = %s", (TOWN, W2))
            assert cur.fetchone()[0] is True
            assert _items(cur, TOWN, W2, "meetings") == []

            cur.execute("SELECT * FROM tmp_weekly_edition ORDER BY 1, 2")
            editions_before = cur.fetchall()
            cur.execute("SELECT * FROM tmp_weekly_edition_item ORDER BY 1")
            items_before = cur.fetchall()

            # A week later: week 3 is due, the pending meeting has been analysed (2 decisions), a meeting recorded in
            # week 2 arrives late, and an analysed meeting's 11th decision is still not late.
            cur.executemany(
                "INSERT INTO tmp_int_weekly_edition__spine VALUES (%s, %s, %s, %s)", [(j, W3, k, n) for j, k, n in spine]
            )
            cur.execute("UPDATE tmp_int_weekly_edition__source SET decision_count = 2 WHERE source_id = 'm-pending'")
            _insert_sources(cur, [
                _source("decision", "d-late-1", TOWN, W1, key="m-pending", rank=13, score=90),
                _source("decision", "d-late-2", TOWN, W1, key="m-pending", rank=14, score=80),
                _source("meeting", "m-late", TOWN, W2, key="m-late", decision_count=None),
                _source("meeting", "m-w3", TOWN, W3, key="m-w3", decision_count=None),
            ])

            cur.execute(
                "INSERT INTO tmp_weekly_edition "
                + _render(EDITION_SQL, incremental=True, started="2026-12-07T12:00:00+00:00", this="tmp_weekly_edition")
            )
            cur.execute(
                "INSERT INTO tmp_weekly_edition_item "
                + _render(ITEM_SQL, incremental=True, started="2026-12-07T12:00:00+00:00", this="tmp_weekly_edition_item")
            )

            # Published rows are untouched; only week 3 was added.
            cur.execute("SELECT * FROM tmp_weekly_edition WHERE week_start < %s ORDER BY 1, 2", (W3,))
            assert cur.fetchall() == editions_before
            cur.execute("SELECT * FROM tmp_weekly_edition_item WHERE week_start < %s ORDER BY 1", (W3,))
            assert cur.fetchall() == items_before
            cur.execute("SELECT count(*) FROM tmp_weekly_edition WHERE week_start = %s", (W3,))
            assert cur.fetchone()[0] == 3

            late = _items(cur, TOWN, W3, "analysed_since")
            assert [r[1] for r in late] == ["d-late-1", "d-late-2", "m-late"]  # decisions first, by score
            assert [r[1] for r in _items(cur, TOWN, W3, "meetings")] == ["m-w3"]
            rollup_late = _items(cur, COUNTY, W3, "analysed_since")
            assert [(r[1], r[2]) for r in rollup_late] == [("d-late-1", TOWN), ("d-late-2", TOWN), ("m-late", TOWN)]
            assert _items(cur, CITY, W3) == []

            # A third run with nothing new appends nothing.
            for sql, this in ((EDITION_SQL, "tmp_weekly_edition"), (ITEM_SQL, "tmp_weekly_edition_item")):
                cur.execute(f"INSERT INTO {this} " + _render(sql, incremental=True, started="2026-12-08T12:00:00+00:00", this=this))
                assert cur.rowcount == 0
    finally:
        conn.close()
