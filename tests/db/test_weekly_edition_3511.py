"""#3511, #3518: weekly editions are append-only, roll up to the county, and put late records in the next edition.

Renders and executes the real dbt SQL of ``weekly_edition`` and ``weekly_edition_item`` against TEMP tables on
``seeded_db``: a first build (not incremental), then a second run (incremental, ``this`` = the stored tables) after a
new week, a late meeting and a late analysis arrive. Checks:
- a published edition and its lines are not rewritten;
- the late meeting, and the decisions of a meeting that was published as still being analysed, go to the next
  edition's ``analysed_since``; a decision of a meeting already analysed when published does not;
- the county roll-up holds its town's lines, naming the town, with the county's own lines first;
- a quiet week has an edition with ``is_quiet`` and no meeting lines;
- only the top 10 decisions of a week get a line, and a record with no link gets none.

#3518 also renders ``int_weekly_edition__spine``: before the launch week only weeks with a recorded meeting get an
edition (roll-ups too), from it every week does; an edition lists its 10 most-discussed topics and keeps the full count
in ``topic_count``; a meeting loaded late for an old week with no edition adds that edition, and late records still land
in the newest edition.
"""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
EDITION_SQL = REPO_ROOT / "dbt_project/models/marts/weekly_edition.sql"
ITEM_SQL = REPO_ROOT / "dbt_project/models/marts/weekly_edition_item.sql"
SPINE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_weekly_edition__spine.sql"

TOWN, COUNTY, CITY = "north_reading_2501748955", "middlesex_25017", "lowell_2537000"
W1, W2, W3 = "2026-11-16", "2026-11-23", "2026-11-30"
URL = "https://www.youtube.com/watch?v=abcdefghijk"


def _render(
    path: Path,
    *,
    incremental: bool,
    started: str,
    this: str,
    vars: dict | None = None,
    last_week: str | None = None,
    refs: dict | None = None,
) -> str:
    env = jinja2.Environment()
    given, tables = vars or {}, refs or {}
    ctx = {
        "config": lambda **_kwargs: "",
        "ref": lambda name: tables.get(name, f"tmp_{name}"),
        "var": lambda name, default=None: given.get(name, default),
        "is_incremental": lambda: incremental,
        "run_started_at": started,
        "this": this,
        "execute": False,
        "weekly_edition_last_week": lambda: f"'{last_week}'::date",
    }
    return env.from_string(path.read_text(encoding="utf-8")).render(**ctx)


def _source(kind, sid, jid, week, *, key=None, url=URL, decision_count=None, rank=None, score=None, title=None):
    return (kind, sid, jid, week, key, title or f"{kind} {sid}", url, decision_count, rank, score)


SOURCE_DDL = """
CREATE TEMP TABLE tmp_int_weekly_edition__source (
    source_kind text, source_id text, jurisdiction_id text, week_start date, meeting_key text, title text,
    source_url text, decision_count integer, decision_rank integer, sort_score double precision,
    summary text, start_seconds integer, occurred_on date, body_name text, outcome text, votes_yes integer,
    votes_no integer, meeting_count integer, weekly_edition_source_id text, start_time text, location text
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


LAUNCH = "2026-11-30"


def _weeks(cur, jid):
    cur.execute(
        "SELECT week_start::text, is_quiet FROM tmp_weekly_edition WHERE jurisdiction_id = %s ORDER BY week_start", (jid,)
    )
    return cur.fetchall()


def _build_spine(cur, table: str, last_week: str) -> None:
    sql = _render(SPINE_SQL, incremental=False, started="", this="", vars={"weekly_edition_launch_week": LAUNCH},
                  last_week=last_week)
    cur.execute(f"CREATE TEMP TABLE {table} AS " + sql)


def _topic(sid, jid, week, title, meetings):
    return ("topic", sid, jid, week, f"m-{jid}-{week}", title, URL, meetings)


@pytest.mark.db
def test_weekly_edition_launch_week_and_topic_cap(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, name text, display_name text, jurisdiction_type text, state_name text);
                INSERT INTO tmp_jurisdictions VALUES
                    ('north_reading_2501748955', 'North Reading', 'North Reading', 'town', 'Massachusetts'),
                    ('middlesex_25017', 'Middlesex County', 'Middlesex County', 'county', 'Massachusetts'),
                    ('lowell_2537000', 'Lowell', 'Lowell', 'city', 'Massachusetts');
                CREATE TEMP TABLE tmp_int_weekly_edition__member (edition_jurisdiction_id text, member_jurisdiction_id text);
                INSERT INTO tmp_int_weekly_edition__member VALUES
                    ('north_reading_2501748955', 'north_reading_2501748955'),
                    ('lowell_2537000', 'lowell_2537000'),
                    ('middlesex_25017', 'middlesex_25017'),
                    ('middlesex_25017', 'north_reading_2501748955'),
                    ('middlesex_25017', 'lowell_2537000');
                """
            )
            cur.execute(SOURCE_DDL)
            # Before the launch week (30 November): the town meets in the weeks of 2 and 16 November, the county
            # on 2 November; the weeks of 9 and 23 November are quiet. The city first meets in the week of 7 December.
            # A meeting in the week of 14 December is after the last full week (7 December) of the first build.
            _insert_sources(cur, [
                _source("meeting", "m-nr-1102", TOWN, "2026-11-02", key="m-nr-1102", decision_count=0),
                _source("meeting", "m-nr-1116", TOWN, "2026-11-16", key="m-nr-1116", decision_count=0),
                _source("meeting", "m-mx-1102", COUNTY, "2026-11-02", key="m-mx-1102", decision_count=0),
                _source("meeting", "m-lo-1207", CITY, "2026-12-07", key="m-lo-1207", decision_count=0),
                _source("meeting", "m-nr-1214", TOWN, "2026-12-14", key="m-nr-1214", decision_count=0),
            ])
            # Topics in the week of 2 November: the town has 12 (one in 3 meetings, eleven tied at 1), the county
            # 2 (each in 2 meetings).
            topics = [_topic("t-nr-01", TOWN, "2026-11-02", "Zoning", 3)]
            topics += [_topic(f"t-nr-{i:02d}", TOWN, "2026-11-02", f"Topic {chr(ord('A') + i)}", 1) for i in range(2, 13)]
            topics += [_topic("t-mx-01", COUNTY, "2026-11-02", "Budget", 2), _topic("t-mx-02", COUNTY, "2026-11-02", "Roads", 2)]
            cur.executemany(
                "INSERT INTO tmp_int_weekly_edition__source (source_kind, source_id, jurisdiction_id, week_start,"
                " meeting_key, title, source_url, meeting_count, occurred_on) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::date)",
                [t + (t[3],) for t in topics],
            )

            _build_spine(cur, "tmp_int_weekly_edition__spine", "2026-12-07")
            cur.execute(
                "CREATE TEMP TABLE tmp_weekly_edition AS "
                + _render(EDITION_SQL, incremental=False, started="2026-12-08T12:00:00+00:00", this="tmp_weekly_edition")
            )
            cur.execute(
                "CREATE TEMP TABLE tmp_weekly_edition_item AS "
                + _render(ITEM_SQL, incremental=False, started="2026-12-08T12:00:00+00:00", this="tmp_weekly_edition_item")
            )

            # Before the launch week only meeting weeks; from it every week, quiet or not.
            assert _weeks(cur, TOWN) == [
                ("2026-11-02", False), ("2026-11-16", False), ("2026-11-30", True), ("2026-12-07", True),
            ]
            # The city's editions start at its first meeting, which is after the launch week.
            assert _weeks(cur, CITY) == [("2026-12-07", False)]
            # The roll-up follows the same rule over its members' meetings.
            assert _weeks(cur, COUNTY) == [
                ("2026-11-02", False), ("2026-11-16", False), ("2026-11-30", True), ("2026-12-07", False),
            ]

            # The cap: 10 topic lines, most meetings first, ties by name; topic_count keeps them all.
            cur.execute(
                "SELECT topic_count FROM tmp_weekly_edition WHERE jurisdiction_id = %s AND week_start = '2026-11-02'",
                (TOWN,),
            )
            assert cur.fetchone()[0] == 12
            town_topics = [r[1] for r in _items(cur, TOWN, "2026-11-02", "topics")]
            assert town_topics == ["t-nr-01"] + [f"t-nr-{i:02d}" for i in range(2, 11)]
            # A roll-up keeps 10 across all its governments, not 10 each; the county's own lines still come first.
            cur.execute(
                "SELECT topic_count FROM tmp_weekly_edition WHERE jurisdiction_id = %s AND week_start = '2026-11-02'",
                (COUNTY,),
            )
            assert cur.fetchone()[0] == 14
            rollup_topics = _items(cur, COUNTY, "2026-11-02", "topics")
            assert [(r[1], r[2]) for r in rollup_topics] == (
                [("t-mx-01", COUNTY), ("t-mx-02", COUNTY), ("t-nr-01", TOWN)]
                + [(f"t-nr-{i:02d}", TOWN) for i in range(2, 9)]
            )
            assert [r[3] for r in rollup_topics] == list(range(1, 11))

            cur.execute("SELECT * FROM tmp_weekly_edition ORDER BY 1, 2")
            editions_before = cur.fetchall()
            cur.execute("SELECT * FROM tmp_weekly_edition_item ORDER BY 1")
            items_before = cur.fetchall()

            # A week later: two meetings arrive late, one in the quiet launch week (it has an edition) and one in
            # the week of 23 November (before the launch week, quiet, so it had no edition).
            _insert_sources(cur, [
                _source("meeting", "m-nr-1123", TOWN, "2026-11-23", key="m-nr-1123", decision_count=0),
                _source("meeting", "m-nr-1130", TOWN, "2026-11-30", key="m-nr-1130", decision_count=0),
            ])
            # The spine is a table model, rebuilt on every run: the second run reads a fresh build of it.
            _build_spine(cur, "tmp_spine_run2", "2026-12-14")
            refs = {"int_weekly_edition__spine": "tmp_spine_run2"}
            for sql, this in ((EDITION_SQL, "tmp_weekly_edition"), (ITEM_SQL, "tmp_weekly_edition_item")):
                cur.execute(
                    f"INSERT INTO {this} "
                    + _render(sql, incremental=True, started="2026-12-15T12:00:00+00:00", this=this, refs=refs)
                )

            # Append-only: nothing published is rewritten.
            cur.execute(
                "SELECT * FROM tmp_weekly_edition WHERE published_at < '2026-12-15T00:00:00+00:00' ORDER BY 1, 2"
            )
            assert cur.fetchall() == editions_before
            cur.execute(
                "SELECT i.* FROM tmp_weekly_edition_item i JOIN tmp_weekly_edition e USING (jurisdiction_id, week_start)"
                " WHERE e.published_at < '2026-12-15T00:00:00+00:00' ORDER BY 1"
            )
            assert cur.fetchall() == items_before
            # The old week now has a meeting, so it gets its edition, with the meeting on it.
            assert _weeks(cur, TOWN) == [
                ("2026-11-02", False), ("2026-11-16", False), ("2026-11-23", False), ("2026-11-30", True),
                ("2026-12-07", True), ("2026-12-14", False),
            ]
            assert [r[1] for r in _items(cur, TOWN, "2026-11-23", "meetings")] == ["m-nr-1123"]
            assert _items(cur, TOWN, "2026-11-23", "analysed_since") == []
            # The late meeting of a published week lands in the newest edition, not in the back-dated one.
            assert [r[1] for r in _items(cur, TOWN, "2026-12-14", "analysed_since")] == ["m-nr-1130"]
            assert [r[1] for r in _items(cur, TOWN, "2026-12-14", "meetings")] == ["m-nr-1214"]
    finally:
        conn.close()


@pytest.mark.db
def test_weekly_edition_item_keeps_upcoming_start_time_and_room(seeded_db: str) -> None:
    """#4577: an upcoming line copies the agenda's posted start time and room; other kinds stay null."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_jurisdictions (jurisdiction_id text, name text, display_name text);
                INSERT INTO tmp_jurisdictions VALUES
                    ('north_reading_2501748955', 'North Reading', 'North Reading');
                CREATE TEMP TABLE tmp_int_weekly_edition__member (edition_jurisdiction_id text, member_jurisdiction_id text);
                INSERT INTO tmp_int_weekly_edition__member VALUES
                    ('north_reading_2501748955', 'north_reading_2501748955');
                CREATE TEMP TABLE tmp_int_weekly_edition__spine (
                    jurisdiction_id text, week_start date, edition_kind text, display_name text);
                INSERT INTO tmp_int_weekly_edition__spine VALUES
                    ('north_reading_2501748955', '2026-11-16', 'place', 'North Reading, Massachusetts');
                """
            )
            cur.execute(SOURCE_DDL)
            _insert_sources(cur, [
                _source("meeting", "m-held", TOWN, W1, key="m-held", decision_count=0),
            ])
            cur.execute(
                """
                INSERT INTO tmp_int_weekly_edition__source (
                    source_kind, source_id, jurisdiction_id, week_start, meeting_key, title, source_url,
                    occurred_on, body_name, start_time, location)
                VALUES (
                    'upcoming', 'u-council', %s, %s::date, 'u-council', 'Town Council', %s,
                    '2026-11-18'::date, 'Town Council', '5:30 PM', 'Council Chamber')
                """,
                (TOWN, W1, URL),
            )
            cur.execute(
                "CREATE TEMP TABLE tmp_weekly_edition AS "
                + _render(EDITION_SQL, incremental=False, started="2026-11-30T12:00:00+00:00", this="tmp_weekly_edition")
            )
            cur.execute(
                "CREATE TEMP TABLE tmp_weekly_edition_item AS "
                + _render(ITEM_SQL, incremental=False, started="2026-11-30T12:00:00+00:00", this="tmp_weekly_edition_item")
            )
            cur.execute(
                "SELECT source_kind, start_time, location FROM tmp_weekly_edition_item"
                " WHERE jurisdiction_id = %s AND week_start = %s ORDER BY source_kind, source_id",
                (TOWN, W1),
            )
            assert cur.fetchall() == [
                ("meeting", None, None),
                ("upcoming", "5:30 PM", "Council Chamber"),
            ]
    finally:
        conn.close()
