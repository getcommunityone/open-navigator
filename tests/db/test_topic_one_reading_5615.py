"""#5615: a topic's public side, meeting count and votes come from one reading, whichever screen shows them.

Runs each screen's own SQL on a throwaway Postgres (``seeded_db``) over the same made-up meetings: the headline
(caption-facts), What happened (/outcomes), Who spoke (/positions and its meeting list), the map (/state-map), What was
said (/meetings), the Votes screen (/local-actions), the timeline and the decisions list. Every place, title and passage
here is made up.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import date
from typing import Any

import asyncpg
import psycopg2
import pytest

from api import topic_readings as readings
from api.routes import data_centers as dc
from api.routes import topic_caption_facts as tcf
from api.routes import topic_outcomes as to
from api.routes import topic_policy as tp
from api.routes import topic_reading_meetings as trm
from api.routes import topic_timeline as tt
from api.routes import topics
from api.topic_actions import actions_sql, meeting_labels_sql
from api.topic_readings import TopicSide

pytestmark = pytest.mark.db

_TEST_DB = "topic_one_reading_5615_test"
LPR, DC, STR, FLUORIDE, PICKLEBALL = 100004, 100001, 100003, 100002, 100006
STATE = {"GA": "Georgia", "OH": "Ohio"}

DDL = """
CREATE TABLE topic_meeting (topic_id int, meeting_key text, video_id text, state_code text, state text,
    jurisdiction_name text, meeting_date date);
CREATE TABLE meeting_source_map (source_id text PRIMARY KEY, meeting_key text);
CREATE TABLE proposition_meeting_reading (video_id text, episode_no int DEFAULT 0, proposition_slug text, topic_id int,
    axis text, state_code text, state text, jurisdiction_id text, jurisdiction_name text, meeting_date date, label text,
    enough_evidence boolean DEFAULT true);
CREATE TABLE topic_meeting_lean (video_id text, topic_id int, state_code text, state text, jurisdiction_name text,
    meeting_date date, public_lean text, public_lean_p numeric, public_position text, public_against boolean,
    public_for boolean, outcome text, outcome_group text, outcome_p numeric, excluded_no_item boolean);
CREATE TABLE data_center_meeting_lean (video_id text, state_code text, jurisdiction_name text, meeting_date date,
    public_lean text, public_lean_p numeric, public_against boolean, dc_outcome text, dc_outcome_p numeric,
    official_lean text, official_lean_p numeric, officials_sided_against_public boolean, jurisdiction_id text,
    excluded_no_item boolean);
CREATE TABLE topic_transcript_link (topic_transcript_link_id text, topic_id int, video_id text, event_title text,
    event_date date, state_code text, state text, city text, jurisdiction_name text, video_url text, n_keyword_hits int,
    evidence_passage text, start_seconds numeric);
CREATE TABLE data_center_meeting_mention (video_id text, meeting_title text, video_url text, evidence text,
    start_seconds numeric, passage_index int, jurisdiction_id text, state_code text);
CREATE TABLE meeting_passage_speaker (topic_transcript_link_id text, speaker_kind text, speaker_display_name text,
    speaker_role text, meeting_passage_speaker_id text, meeting_speaker_intro_id text, attribution_tier text);
CREATE TABLE meeting_comment (video_id text, jurisdiction_id text, jurisdiction_name text, comment_index int,
    speaker_display_name text, same_name_number int, speaker_key text, is_public_comment boolean, possible_minor boolean,
    topic_ids int[]);
CREATE TABLE jurisdictions (jurisdiction_id text, jurisdiction_type text);
CREATE TABLE meeting_video_kind (video_id text, is_public_meeting boolean);
CREATE TABLE meeting_headline (video_id text, title text, summary text, decisions jsonb);
"""


class _Warehouse:
    """The made-up record: what each helper adds is one real-life thing (a meeting, a second recording, a reading)."""

    def __init__(self) -> None:
        self.rows: dict[str, list[dict[str, Any]]] = {}
        self.n = 0

    def _add(self, table: str, **row: Any) -> None:
        self.rows.setdefault(table, []).append(row)

    def meeting(
        self, topic: int, key: str, state: str | None = "GA", *, title: str | None = "City Council Regular Meeting",
        passage: str = "the item came up", own: bool = True, link: bool = True, copies: tuple[str, ...] = (),
    ) -> None:
        self.n += 1
        day, name = date(2026, 1 + self.n % 9, 1 + self.n % 27), f"Place {self.n}"
        where = {"state_code": state, "state": STATE.get(state or ""), "jurisdiction_name": name}
        if own:
            self._add("topic_meeting", topic_id=topic, meeting_key=key, video_id=key, meeting_date=day, **where)
        for v in (key, *copies):
            self._add("meeting_source_map", source_id=v, meeting_key=key)
            if link:
                self._add(
                    "topic_transcript_link", topic_transcript_link_id=f"{topic}-{v}", topic_id=topic, video_id=v,
                    event_title=title, event_date=day, city=None, video_url=f"https://example.org/{v}", n_keyword_hits=1,
                    evidence_passage=passage, start_seconds=None, **where,
                )
            elif topic == DC:
                self._add(
                    "data_center_meeting_mention", video_id=v, meeting_title=title, video_url=f"https://example.org/{v}",
                    evidence=passage, start_seconds=60, passage_index=0, jurisdiction_id="j1", state_code=state,
                )

    def read(self, topic: int, video: str, slug: str, axis: str, *labels: str, state: str = "GA", enough: bool = True) -> None:
        for i, label in enumerate(labels):
            self._add(
                "proposition_meeting_reading", video_id=video, episode_no=i, proposition_slug=slug, topic_id=topic, axis=axis,
                state_code=state, state=STATE[state], jurisdiction_id="j1", jurisdiction_name="As read", label=label,
                enough_evidence=enough,
            )

    def older(self, topic: int, video: str, action: str = "discussed_no_action", p: float = 0.9, public: str = "did_not_speak") -> None:
        lean = {"public_lean": public, "public_lean_p": 0.9, "public_against": public == "mostly_opposed", "excluded_no_item": False}
        if topic == DC:
            self._add("data_center_meeting_lean", video_id=video, dc_outcome=action, dc_outcome_p=p, **lean)
        else:
            self._add(
                "topic_meeting_lean", video_id=video, topic_id=topic, outcome=action, outcome_group=action, outcome_p=p,
                public_for=False, **lean,
            )


def _database(base_dsn: str) -> str:
    admin = psycopg2.connect(base_dsn)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {_TEST_DB} WITH (FORCE)")
            cur.execute(f"CREATE DATABASE {_TEST_DB}")
    finally:
        admin.close()
    base, sep, query = base_dsn.partition("?")
    return f"{base.rsplit('/', 1)[0]}/{_TEST_DB}{sep}{query}"


def _run(base_dsn: str, w: _Warehouse, body: Any) -> Any:
    """``body(conn)`` over a fresh database holding ``w``'s rows."""

    async def go() -> Any:
        conn = await asyncpg.connect(_database(base_dsn))
        try:
            await conn.execute(DDL)
            for table, rows in w.rows.items():
                for row in rows:
                    marks = ", ".join(f"${i}" for i in range(1, len(row) + 1))
                    await conn.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({marks})", *row.values())
            return await body(conn)
        finally:
            await conn.close()

    return asyncio.run(go())


async def _public_everywhere(conn: Any, topic: int, state: str | None, slug: str) -> dict[str, dict[str, int]]:
    """against / for / split / silent for one place, by each screen's own SQL."""
    sql, params = tcf.build_v4_lean_sql(topic, state, None, TopicSide.public, slug)
    facts = dict(await conn.fetchrow(sql, *params))
    out = {
        "headline": {
            "against": facts["public_against_meetings"], "for": facts["public_for_meetings"],
            "split": facts["public_split_meetings"], "silent": facts["public_silent_meetings"],
        }
    }
    step = to.shape_public(facts, await conn.fetch(to.public_examples_sql(), topic, state, None, slug))
    out["what happened"] = {
        "against": step.by_lean.get("opposed", 0), "for": step.by_lean.get("supportive", 0),
        "split": step.by_lean.get("mixed", 0), "silent": step.silent,
    }
    assert len(step.examples) == min(step.count, to.EXAMPLES)

    rows = await conn.fetch(tp.v4_positions_sql(TopicSide.public), topic, slug, state)
    out["who spoke"] = {s: sum(r["meetings"] for r in rows if r["stance"] == s) for s in readings.STANCES}

    listed = {}
    for s in readings.STANCES:
        _, count_sql, params = trm.build_v4_sql(topic, s, TopicSide.public, slug, state, None, 25, 0)
        listed[s] = await conn.fetchval(count_sql, *params[:-2])
    out["who spoke, listed"] = listed

    rows = await conn.fetch(readings.v4_counts_by("state_code", TopicSide.public), topic, state, slug)
    out["map"] = {s: sum(r[f"{s}_meetings"] for r in rows) for s in readings.STANCES}

    first_sql, _ = topics.said_sql(TopicSide.public, slug, False, topic == DC)
    said, _ = topics.split_tally(await conn.fetch(first_sql, topic, state, None, 1, 0, "newest"))
    out["what was said"] = {"against": said["against"], "for": said["for_"], "split": said["split"], "silent": said["silent"]}
    return out


async def _said(conn: Any, topic: int, state: str | None, slug: str) -> tuple[dict[str, int], list[dict[str, Any]]]:
    first_sql, later_sql = topics.said_sql(TopicSide.public, slug, False, topic == DC)
    counts, items = topics.split_tally(await conn.fetch(first_sql, topic, state, None, 60, 0, "people"))
    assert [dict(r) for r in await conn.fetch(later_sql, topic, state, None, 60, 0, "people")] == items
    assert await conn.fetchval(topics._SAID_TOTAL_SQL, topic, state, None) == counts["total"] == len(items)
    return counts, items


def _public_record() -> _Warehouse:
    w = _Warehouse()
    buy, limits = "license-plate-readers.p1-procure", "license-plate-readers.p2-limits"
    w.meeting(LPR, "ga-against", copies=("ga-against-2",))  # one meeting, two recordings, both read
    w.read(LPR, "ga-against", buy, "public_presence", "against_only")
    w.read(LPR, "ga-against-2", buy, "public_presence", "against_only")
    w.meeting(LPR, "ga-second-copy", copies=("ga-second-copy-2",))  # only the other recording was read
    w.read(LPR, "ga-second-copy-2", limits, "public_presence", "for_only")  # for limits = against the cameras
    w.meeting(LPR, "ga-silent")
    w.read(LPR, "ga-silent", buy, "public_presence", "did_not_speak")
    w.meeting(LPR, "ga-unread")
    w.older(LPR, "ga-unread", public="mostly_opposed")  # the older reading alone is not a count
    w.meeting(LPR, "ga-thin")
    w.read(LPR, "ga-thin", buy, "public_presence", "against_only", enough=False)
    w.meeting(LPR, "oh-for", "OH")
    w.read(LPR, "oh-for", buy, "public_presence", "for_only", state="OH")
    w.meeting(LPR, "oh-split", "OH")
    w.read(LPR, "oh-split", buy, "public_presence", "for_only", "against_only", state="OH")
    w.meeting(LPR, "oh-not-ours", "OH", own=False)  # read, but not one of the topic's meetings (undated, say)
    w.read(LPR, "oh-not-ours", buy, "public_presence", "against_only", state="OH")
    w.meeting(LPR, "no-state", None)  # in no state's count, so not in the nation's
    w.read(LPR, "no-state", buy, "public_presence", "against_only")
    return w


def test_every_screen_counts_the_same_meetings_where_the_public_spoke(seeded_db: str) -> None:
    want = {
        None: {"against": 2, "for": 1, "split": 1, "silent": 1},
        "GA": {"against": 2, "for": 0, "split": 0, "silent": 1},
        "OH": {"against": 0, "for": 1, "split": 1, "silent": 0},
    }

    async def body(conn: Any) -> Any:
        return {st: await _public_everywhere(conn, LPR, st, "all") for st in want}

    got = _run(seeded_db, _public_record(), body)
    for st, screens in got.items():
        for screen, counts in screens.items():
            assert counts == want[st], (st or "nation", screen)


def test_the_maps_quotes_say_the_side_the_map_counts(seeded_db: str) -> None:
    """Each state's quotes carry the counts' side for their meeting, and a meeting where the public took one comes first."""
    order = {"against": 0, "for": 0, "split": 0}

    async def body(conn: Any) -> Any:
        return await topics.fetch_newest_per_state(conn, LPR, None, 6), await topics.fetch_newest_per_state(conn, LPR, "GA")

    many, one = _run(seeded_db, _public_record(), body)
    got = {r["video_id"]: r["public_stance"] for r in many}
    want = {
        "ga-against": "against", "ga-against-2": "against", "ga-second-copy": "against", "ga-second-copy-2": "against",
        "ga-silent": "silent", "ga-unread": None, "ga-thin": None, "oh-for": "for", "oh-split": "split", "oh-not-ours": None,
    }
    assert got.items() <= want.items() and {"ga-against", "oh-for", "oh-split"} <= got.keys()
    for st in STATE:
        ranks = [order.get(r["public_stance"], 1) for r in many if r["state_code"] == st]
        assert ranks == sorted(ranks)
    assert [r["public_stance"] for r in one] == ["against"]


def test_the_data_center_pages_totals_are_the_shared_counts(seeded_db: str) -> None:
    """/data-centers/positions: nation, map and scope; the governments' rows and each passage's label say the same."""
    w = _Warehouse()
    ask = "data-centers.p1-approve-project"
    for name, state, label, action, newer in (
        ("ga-1", "GA", "against_only", "denied", "rejected"), ("ga-2", "GA", "did_not_speak", "moratorium", "discussed_no_action"),
        ("oh-1", "OH", "both_heard", "tabled_or_deferred", "continued"), ("oh-2", "OH", "for_only", "approved", "adopted"),
    ):
        w.meeting(DC, name, state, link=False, copies=(f"{name}-copy",) if name == "ga-1" else ())
        w.older(DC, name, action, 0.9, public="mostly_opposed")  # the older reading says "against" of all four
        w.read(DC, name, ask, "public_presence", label, state=state)
        w.read(DC, name, ask, "outcome", newer, state=state)

    async def body(conn: Any) -> Any:
        async def totals(st: str | None) -> tuple[Any, Any, Any]:
            by_state: dict[str, dict[str, int]] = {}
            us = dc.LeanTotals(public_against_meetings=99, stopped_meetings=99)
            here = dc.LeanTotals(public_against_meetings=99, stopped_meetings=99) if st else us
            await conn.execute("UPDATE data_center_meeting_lean l SET state_code = t.state_code FROM topic_meeting t WHERE t.video_id = l.video_id")
            await dc._share_public_reading(conn, dc.build_scope(st, None, None), by_state, us, here)
            return by_state, us, here

        ids = ["ga-1", "ga-1-copy", "ga-2", "oh-1", "oh-2"]
        passages = [{"video_id": v} for v in ids]
        await dc._mention_lean(conn, passages)
        sql, params = dc.build_lean_by_place_query("GA", None, None)
        return await totals(None), await totals("GA"), passages, await conn.fetch(sql, *params)

    (states, us, _), (_, _, ga), passages, places = _run(seeded_db, w, body)
    assert {c: r["public_against_meetings"] for c, r in states.items()} == {"GA": 1}
    assert (us.public_against_meetings, us.public_for_meetings, us.public_mixed_meetings, us.public_spoke_meetings) == (1, 1, 1, 3)
    assert us.stopped_meetings == 2 and us.public_against_states == 1
    assert (ga.public_against_meetings, ga.public_spoke_meetings, ga.stopped_meetings) == (1, 1, 1)
    assert [r["public_against_meetings"] for r in places] == [1]  # its two recordings are one meeting
    assert {p["video_id"]: (p["ai_outcome"], p["ai_public_lean"]) for p in passages} == {
        "ga-1": ("denied", "mostly_opposed"), "ga-1-copy": ("denied", "mostly_opposed"),
        "ga-2": (None, "no_public_comment_on_data_center"), "oh-1": ("tabled_or_deferred", "mixed"),
        "oh-2": ("approved", "mostly_supported"),
    }


def test_what_was_said_is_the_topics_own_list_once_each(seeded_db: str) -> None:
    async def body(conn: Any) -> Any:
        return await _said(conn, LPR, None, "all"), await _said(conn, LPR, "GA", "all")

    (us, items), (ga, _) = _run(seeded_db, _public_record(), body)
    assert us["total"] == 7 and ga["total"] == 5  # ten recordings of eight meetings, one of them in no state
    assert len({i["video_id"] for i in items}) == 7
    # Read = one of the four answers; a meeting nobody read (or read without enough to go on) is unread, never in passing.
    assert us["against"] + us["for_"] + us["split"] + us["silent"] == 5 and us["unread"] == 2
    assert us["in_passing"] == 1 == ga["in_passing"]
    order = [topics.said_meeting({**i, "meeting_url": None}).in_passing for i in items]
    assert order == [False] * 6 + [True]  # the page's "Mentioned in passing" group is the end of the list
    c = topics.said_counts(us)
    assert topics.read_total(c) == 5 and topics.read_total(None) is None


def test_data_centers_keep_a_meeting_whose_passage_is_in_their_own_table(seeded_db: str) -> None:
    w = _Warehouse()
    w.meeting(DC, "linked")
    w.meeting(DC, "own-table", link=False, passage="a <mark>data center</mark> on Main Street")

    async def body(conn: Any) -> Any:
        return await _said(conn, DC, None, "all")

    counts, items = _run(seeded_db, w, body)
    assert counts["total"] == 2
    card = next(i for i in items if i["video_id"] == "own-table")
    assert card["evidence_passage"] == "a <mark>data center</mark> on Main Street" and card["event_title"]


def test_a_topic_without_transcript_links_has_no_list(seeded_db: str) -> None:
    w = _Warehouse()
    w.meeting(LPR, "civic", link=False)

    async def body(conn: Any) -> Any:
        return await conn.fetchval(topics._SAID_TOTAL_SQL, LPR, None, None)

    assert _run(seeded_db, w, body) == 0


COUNCIL = "City Council Regular Meeting"
#: (name, older action, how sure, newer labels, title, shown?)
CASES: list[tuple[str, str, float, tuple[str, ...], str | None, bool]] = [
    ("both-say-it-passed", "advanced", 0.55, ("adopted",), COUNCIL, True),
    ("both-say-it-failed", "blocked", 0.55, ("rejected",), COUNCIL, True),
    ("both-say-it-waited", "tabled_or_deferred", 0.55, ("continued",), COUNCIL, True),
    ("newer-says-it-waited", "advanced", 0.99, ("continued",), COUNCIL, False),
    ("newer-says-only-talk", "advanced", 0.99, ("discussed_no_action",), COUNCIL, False),
    ("newer-says-no-item", "advanced", 0.99, ("no_item",), COUNCIL, False),
    ("newer-cannot-tell-sure", "advanced", 0.85, ("unclear",), COUNCIL, True),
    ("newer-cannot-tell-unsure", "advanced", 0.75, ("unclear",), COUNCIL, False),
    ("never-reread-sure", "blocked", 0.8, (), COUNCIL, True),
    ("never-reread-unsure", "blocked", 0.79, (), COUNCIL, False),
    ("no-title", "advanced", 0.95, (), None, True),
    ("candidate-forum", "advanced", 0.99, ("adopted",), "Council Candidate Forum: Ward 3", False),
    ("election-night", "advanced", 0.99, ("adopted",), "Election Night Coverage", False),
    ("news-conference", "advanced", 0.99, (), "Mayor's News Conference", False),
    ("interview", "advanced", 0.99, (), "Interview with the city manager", False),
    ("broadcast", "advanced", 0.99, (), "Morning Broadcast", False),
    ("broadcast-of-a-meeting", "advanced", 0.99, (), "City Council Meeting (broadcast)", True),
]


def test_a_vote_needs_the_newer_reading_or_a_sure_older_one(seeded_db: str) -> None:
    w = _Warehouse()
    for name, action, p, newer, title, _ in CASES:
        w.meeting(STR, name, title=title)
        w.older(STR, name, action, p)
        w.read(STR, name, "short-term-rentals.p1-permit", "outcome", *newer)
    # One meeting under two video ids, both read as acting: one vote, and the surer reading names it.
    w.meeting(STR, "two-ids", "OH", copies=("two-ids-2",))
    w.older(STR, "two-ids", "advanced", 0.85)
    w.older(STR, "two-ids-2", "blocked", 0.95)
    # A recording that is not one of the topic's meetings has no vote either.
    w.meeting(STR, "not-ours", own=False)
    w.older(STR, "not-ours", "advanced", 0.99)
    want = {name for name, *_, shown in CASES if shown}

    async def body(conn: Any) -> Any:
        votes = await conn.fetch(actions_sql(False), STR, None, None)
        said, items = await _said(conn, STR, None, "all")
        sql, params = tt.milestones_sql("short-term-rentals", tt.build_scope(None, None), STR)
        marks = await conn.fetch(sql, *params)
        asked = [r["video_id"] for r in await conn.fetch("SELECT video_id FROM topic_transcript_link")]
        decided = await conn.fetch(meeting_labels_sql("all", False), STR, asked)
        by_state = {st: len(await conn.fetch(actions_sql(False), STR, st, None)) for st in STATE}
        return votes, said, items, marks, decided, by_state

    votes, said, items, marks, decided, by_state = _run(seeded_db, w, body)
    kinds = {r["video_id"]: r["action"] for r in votes}
    assert set(kinds) - {"two-ids-2"} == want
    assert kinds["two-ids-2"] == "blocked" and len(votes) == len(want) + 1
    assert by_state == {"GA": len(want), "OH": 1}
    # The Votes screen, What happened, the timeline, What was said and the decisions list: the same meetings.
    step, page = to.shape_actions(votes), tp.shape_actions("short-term-rentals", None, votes)
    assert step.count == page.total == len(votes) and page.undated == 0
    assert Counter(r["outcome"] for r in marks) == Counter(kinds.values())
    assert said["vote_advanced"] + said["vote_blocked"] + said["vote_tabled"] == len(votes)
    assert {i["meeting_key"] for i in items if i["vote"]} == want | {"two-ids"}
    assert {r["video_id"] for r in decided if r["vote"]} == want | {"two-ids", "two-ids-2"}


def test_a_data_center_moratorium_and_approval_read_as_votes_everywhere(seeded_db: str) -> None:
    w = _Warehouse()
    for name, action, newer in (
        ("ok", "approved", ("adopted",)), ("no", "denied", ("rejected",)), ("wait", "tabled_or_deferred", ("continued",)),
        ("pause", "moratorium", ("adopted",)), ("talk", "approved", ("discussed_no_action",)),
    ):
        w.meeting(DC, name, link=name != "pause")
        w.older(DC, name, action, 0.6)
        w.read(DC, name, "data-centers.p1-approve-project", "outcome", *newer)

    async def body(conn: Any) -> Any:
        votes = await conn.fetch(actions_sql(True), DC, "GA", None)
        return votes, (await _said(conn, DC, "GA", "all"))[0]

    votes, said = _run(seeded_db, w, body)
    assert to.shape_actions(votes).by_outcome == {"advanced": 1, "blocked": 1, "tabled": 1, "moratorium": 1}
    assert (said["vote_advanced"], said["vote_blocked"], said["vote_tabled"]) == (1, 2, 1)


def test_water_fluoridation_votes_name_the_policy(seeded_db: str) -> None:
    shown = {
        "keep": ("advanced", "a motion to continue adding <mark>fluoride</mark> to the water"),
        "end": ("blocked", "the ordinance ending <mark>fluoridation</mark> passed"),
        "later": ("tabled_or_deferred", "we will bring <mark>fluoride</mark> back in the spring"),
    }
    hidden = {
        "chemicals": ("advanced", "motion to approve the purchase of <mark>fluoride</mark> for the plant"),
        "pump": ("advanced", "a vote on the <mark>fluoride</mark> feed system"),
        "grant": ("advanced", "a resolution accepting a grant for <mark>fluoride</mark>"),
        "no-vote-words": ("advanced", "the dentist spoke about <mark>fluoride</mark> and teeth"),
    }
    w = _Warehouse()
    for name, (action, passage) in {**shown, **hidden}.items():
        w.meeting(FLUORIDE, name, passage=passage)
        w.older(FLUORIDE, name, action, 0.95)

    async def body(conn: Any) -> Any:
        return {r["video_id"] for r in await conn.fetch(actions_sql(False), FLUORIDE, None, None)}

    assert _run(seeded_db, w, body) == set(shown)


def test_a_notice_that_courts_are_closed_is_not_a_vote_to_stop_them(seeded_db: str) -> None:
    w = _Warehouse()
    w.meeting(PICKLEBALL, "notice", passage="the <mark>pickleball</mark> courts are closed until further notice")
    w.meeting(PICKLEBALL, "vote", passage="the motion to build <mark>pickleball</mark> courts failed")
    for v in ("notice", "vote"):
        w.older(PICKLEBALL, v, "blocked", 0.95)

    async def body(conn: Any) -> Any:
        return [r["video_id"] for r in await conn.fetch(actions_sql(False), PICKLEBALL, None, None)]

    assert _run(seeded_db, w, body) == ["vote"]
