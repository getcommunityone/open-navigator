"""People and position on "What was said", and decisions on the topic vs in passing (#1293).

GET /api/topics/{id}/meetings carries who spoke (meeting_passage_speaker, named commenters from meeting_comment) and a
position chip from the most specific real source; GET /api/topics/{id}/decisions splits decisions into "on the topic"
and "mentioned in passing" (api/routes/topic_relevance.py). The DB layer is mocked; rows are test stand-ins, not warehouse
figures, except the two Alabama headlines, which are quoted from the record the owner flagged.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, topics
from api.topic_readings import TopicSide
from api.routes.topic_relevance import TOPIC_RULES, classify_decision, classify_recorded


def _row(**kw: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "topic_transcript_link_id": "t1", "video_id": "v1", "event_title": "BOC Meeting", "event_date": dt.date(2026, 5, 14),
        "state_code": "GA", "state": "Georgia", "city": None, "jurisdiction_name": "Fayette County",
        "video_url": "https://www.youtube.com/watch?v=v1", "evidence_passage": "the <mark>fluoride</mark> feed system",
        "n_keyword_hits": 1, "public_stance": None, "public_position": None, "vote": None, "speaker_kind": None,
        "speaker_display_name": None, "speaker_role": None, "commenter_count": 0, "commenters": None, "said_rank": 3,
    }
    base.update(kw)
    return base


COUNTS = {"total": 3, "against": 1, "for_": 0, "split": 0, "silent": 2, "unread": 0, "vote_advanced": 1,
          "vote_blocked": 0, "vote_tabled": 0, "with_person": 1, "public_position_meetings": 1, "in_passing": 1}


class _Conn:
    def __init__(self, rows: list[dict[str, Any]], counts: dict[str, Any] | None = None):
        self.rows = rows
        self.counts = counts
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "SELECT DISTINCT proposition_slug" in sql:
            return []  # no v4 readings: the v1 path
        self.calls.append((sql, params))
        if "event_meeting e WHERE e.video_id" in sql:
            return [{"video_id": "v2", "event_meeting_id": 42}]
        if "tally AS (" in sql:  # the first page carries the scope's counts on every row (#5615)
            return [{**r, **{f"tally_{k}": v for k, v in (self.counts or {}).items()}} for r in self.rows]
        return self.rows

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.counts

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return 3


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: Any, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _get


# --- /meetings -----------------------------------------------------------------------------------------------------------


def test_meetings_carry_people_position_and_counts(get):
    rows = [
        _row(video_id="v2", topic_transcript_link_id="t2", public_stance="against", public_position="oppose_local_choice",
             speaker_kind="resident", speaker_display_name="Amy Nolan", speaker_role="Resident",
             commenters=["Amy N.", "Tracy B.", "Bob Smith", "Lee K."], commenter_count=4, said_rank=0),
        _row(video_id="v1", public_stance="silent", vote="advanced", said_rank=1),
        _row(video_id="v3", topic_transcript_link_id="t3", public_stance="silent", said_rank=3),
    ]
    conn = _Conn(rows, COUNTS)
    r = get(conn, "/api/topics/100002/meetings", {"state": "ga", "limit": 8, "sort": "people"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 3
    assert body["position_counts"]["against"] == 1 and body["position_counts"]["for"] == 1 - 1
    assert body["position_counts"]["in_passing"] == 1
    assert body["read_total"] == 3  # 1 against and 2 silent (#5615)
    a, b, c = body["items"]
    # The meeting's public position, in the five-position words where they agree with the side; a resident is First L.
    assert a["position"] == "oppose_local_choice" and a["position_source"] == "meeting"
    assert a["speaker_display_name"] == "Amy N." and a["speaker_role"] == "Resident"
    # The speaker is not repeated among the commenters; a full name is cut to First L.; at most 3 names.
    assert a["commenters"] == ["Tracy B.", "Bob S.", "Lee K."] and a["commenter_count"] == 3
    assert a["meeting_url"] == "/meetings/42" and a["in_passing"] is False
    # No public side: the body's action is the chip.
    assert b["position"] == "advanced" and b["position_source"] == "vote" and b["public_stance"] == "silent"
    # Nothing on record: no chip, no person, under "Mentioned in passing".
    assert c["position"] is None and c["position_source"] is None and c["speaker_display_name"] is None
    assert c["in_passing"] is True
    sql, params = next((s, p) for s, p in conn.calls if "LIMIT $4" in s)
    assert params == (100002, "GA", None, 8, 0, "people")
    assert "possible_minor" in sql and "is_public_comment" in sql and "school_district" in sql


def test_unknown_sort_is_newest():
    conn = _Conn([], COUNTS)

    async def go():
        async def pool():
            return _Pool(conn)

        topics.get_db_pool, old = pool, topics.get_db_pool  # type: ignore[assignment]
        try:
            return await topics.list_topic_meetings(topic_id=1, state=None, city=None, limit=5, offset=0, sort="drop table", side=TopicSide.public, proposition=None)
        finally:
            topics.get_db_pool = old  # type: ignore[assignment]

    asyncio.run(go())
    _, params = next((s, p) for s, p in conn.calls if "LIMIT $4" in s)
    assert params[-1] == "newest"


def test_a_meeting_nobody_read_is_not_in_passing(get):
    """#5615: "in passing" is something a reading found. A meeting no reading covers has no such finding."""
    counts = {**COUNTS, "total": 3, "against": 0, "silent": 1, "unread": 2, "public_position_meetings": 0}
    body = get(_Conn([_row(said_rank=2), _row(video_id="v9", public_stance="silent", said_rank=3)], counts),
               "/api/topics/100002/meetings", {"sort": "people"}).json()
    assert [i["in_passing"] for i in body["items"]] == [False, True]
    assert body["read_total"] == 1 and body["position_counts"]["unread"] == 2


def test_later_pages_skip_the_counts(get):
    conn = _Conn([_row()], COUNTS)
    body = get(conn, "/api/topics/100002/meetings", {"offset": 8}).json()
    assert body["position_counts"] is None and body["read_total"] is None and body["total"] == 3
    assert not any("count(*) FILTER" in s for s, _ in conn.calls)


@pytest.mark.parametrize(
    ("stance", "five", "vote", "want"),
    [
        ("against", "oppose_ban_all", None, ("oppose_ban_all", "meeting", "oppose_ban_all")),
        # A five-position reading on the other side never overrides the lean (the chip must match the counts).
        ("against", "support_local_choice", None, ("against", "meeting", None)),
        ("for", None, "blocked", ("for", "meeting", None)),
        ("split", "oppose_local_choice", None, ("split", "meeting", None)),
        ("silent", None, "tabled_or_deferred", ("tabled_or_deferred", "vote", None)),
        ("silent", None, "discussed_no_action", (None, None, None)),
        (None, None, None, (None, None, None)),
    ],
)
def test_said_position_takes_the_most_specific_real_source(stance, five, vote, want):
    assert topics.said_position(stance, five, vote) == want


# --- /decisions ----------------------------------------------------------------------------------------------------------

# Quoted from the record the owner flagged on /stories/guns?state=AL (Shelby County and Wetumpka).
SHELBY = (
    "Capital Improvement Plan Funds Reallocated from Firearms Training Project",
    (
        "The commission sent down without recommendation the reallocation of $350,000 from the firearms training unit "
        "BURM reclamation project to emergency backup generators."
    ),
)
WETUMPKA = (
    "Firearms Sale Permit Granted to Dunham's Athleisure Corporation",
    "Permission is granted for Dunham's Athleisure Corporation to sell firearms at 4896 US Highway 231.",
)


def test_shelby_budget_move_is_in_passing_even_if_the_body_acted():
    rel, basis = classify_decision("guns", *SHELBY, public_stance="against", vote="blocked")
    assert rel == "in_passing" and "training" in basis


def test_wetumpka_sale_permit_is_in_passing_without_a_public_side():
    assert classify_decision("guns", *WETUMPKA)[0] == "in_passing"
    # The body approving a store's permit is not enough: nobody debated a limit on firearms.
    assert classify_decision("guns", *WETUMPKA, vote="blocked")[0] == "in_passing"
    # Residents taking a side on it at that meeting is the evidence that makes it a gun-control decision.
    assert classify_decision("guns", *WETUMPKA, public_stance="for")[0] == "on_topic"


@pytest.mark.parametrize(
    "headline",
    [
        "Prohibiting felons from possessing firearms",
        "Village Board Adopts Resolution on Gun Violence calling for action on assault weapons",
        "Second Amendment sanctuary resolution adopted",
        "Rezoning for shooting range receives unfavorable recommendation",
    ],
)
def test_named_gun_policy_is_on_topic(headline):
    assert classify_decision("guns", headline, None)[0] == "on_topic"


def test_passive_mention_of_prohibited_people_is_not_a_policy():
    rel, _ = classify_decision(
        "guns", "Updating the Law Enforcement Tactical System",
        "a database of individuals prohibited from possessing firearms",
    )
    assert rel == "in_passing"


def test_unknown_topic_needs_the_meeting_reading():
    assert classify_decision("violent-crime", "Homicide unit budget", None)[0] == "in_passing"
    assert classify_decision("violent-crime", "Homicide unit budget", None, vote="advanced")[0] == "on_topic"


@pytest.mark.parametrize(
    "headline",
    [
        "Council sets new pickleball court fees",
        "Pickleball league membership rates approved",
        "Sponsorship accepted for the Pickle Ball tournament",
    ],
)
def test_a_headline_that_names_pickleball_is_about_pickleball(headline):
    """#5615: fees, memberships and sponsorships were "in passing" however plainly the headline named the sport."""
    rel, basis = classify_decision("pickleball", headline, "The fee schedule was adopted.")
    assert rel == "on_topic" and "headline" in basis


def test_a_statement_that_only_mentions_pickleball_fees_stays_in_passing():
    rel, _ = classify_decision(
        "pickleball", "Parks fee schedule adopted", "Fees for the pool, the gym and the pickleball membership go up in July."
    )
    assert rel == "in_passing"


@pytest.mark.parametrize(
    "headline",
    [
        "Purchase of fluoride for the water plant approved",
        "Grant accepted for the fluoridation system",
        "Fluoride pump replacement approved",
    ],
)
def test_buying_fluoride_is_not_a_fluoridation_decision(headline):
    """#5615: a purchase, a pump or a grant says nothing about whether to fluoridate."""
    assert classify_decision("water-fluoridation", headline, None, vote="advanced")[0] == "in_passing"


def test_every_rule_compiles():
    for rules in TOPIC_RULES.values():
        for kind in ("headline", "on", "off", "needs_reading"):
            rules.match(kind, "x")


class _DecisionConn(_Conn):
    """Answers each query of the decisions route (#6071) from its own rows."""

    def __init__(self, slug: str, table: list[dict[str, Any]], mentions: list[dict[str, Any]], details: list[dict[str, Any]] | None = None):
        super().__init__([])
        self.slug, self.table, self.mentions, self.details = slug, table, mentions, details or []

    async def fetchval(self, sql: str, *params: Any):
        return self.slug

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if sql == topics._TOPIC_DECISION_ROWS_SQL:
            return self.table
        if sql == topics._DECISIONS_IN_PASSING_SQL:
            return self.mentions
        if sql == topics._DECISION_DETAIL_SQL:
            return [d for d in self.details if d["event_decision_id"] in params[0]]
        if sql == topics._MEETING_BODY_SQL:
            return [{"id": str(i), "body_name": "Test County Commission", "jurisdiction_type": None, "source_url": None} for i in params[0]]
        if sql == topics._OPENPUBLICA_BODY_SQL:
            return [
                {"id": i, "body_name": "Default View" if i == "op2" else "City Council", "jurisdiction_type": "city", "source_url": f"https://example.org/m/{i}"}
                for i in params[0]
            ]
        return []


def _decided(decision_id: str, headline: str, **over: Any) -> dict[str, Any]:
    """A topic_decision row (test stand-in, not a warehouse figure)."""
    return {
        "decision_id": decision_id, "source": "youtube", "contested": True, "headline": headline, "outcome": "Approved",
        "votes_for": None, "votes_against": None, "jurisdiction_name": "Testville", "state_code": "AL", "state": "Alabama",
        "event_meeting_id": 7, "meeting_id": None, "video_id": "abcdefghijk", "meeting_date": "2026-04-08", **over,
    }


def _decisions(get, monkeypatch, conn: _DecisionConn, params: dict[str, Any] | None = None) -> dict[str, Any]:
    async def tsq(_topic_id: int) -> str:
        return "firearm | firearms"

    monkeypatch.setattr(search, "resolve_topic_tsquery", tsq)
    r = get(conn, "/api/topics/100005/decisions", params or {"state": "al"})
    assert r.status_code == 200, r.text
    return r.json()


def test_decisions_come_from_the_shared_table_and_open_our_own_pages(get, monkeypatch):
    table = [
        _decided("d2", "Prohibiting felons from possessing firearms", votes_for=7, votes_against=0),
        _decided("u1", "Firearms ordinance, second reading", contested=False, outcome="approved"),
        _decided("p1", "Resolution on firearms storage passed.", source="openpublica", contested=False, outcome="approved",
                 votes_for=5, votes_against=1, event_meeting_id=None, meeting_id="op1", video_id="zzzzzzzzzzz"),
        _decided("p2", "Firearms discharge ordinance (contested).", source="openpublica", outcome="failed",
                 votes_for=2, votes_against=3, event_meeting_id=None, meeting_id="op2", video_id="zzzzzzzzzzz"),
    ]
    details = [{
        "event_decision_id": "d2", "decision_statement": "Firearms rule adopted.", "jurisdiction_type": "city", "excerpt": "<mark>Firearms</mark> rule",
        "competing_views": '{"dominant_view": {"held_by": ["lee_busby_councilor_tuscaloosa", "scott_holmes_unknown_tuscaloosa"]}, "counter_views": []}',
        "speaker_ids": None,
    }]
    conn = _DecisionConn("guns", table, [], details)
    body = _decisions(get, monkeypatch, conn)
    assert (body["total"], body["on_topic_total"], body["in_passing_total"]) == (4, 4, 0)
    debated, routine, vote, contested_vote = body["on_topic"]
    assert (debated["decision_url"], debated["meeting_url"]) == ("/decisions/d2", "/meetings/7")
    assert debated["event_decision_id"] == debated["decision_id"] == "d2" and debated["excerpt"] == "<mark>Firearms</mark> rule"
    assert debated["meeting_name"] == "Test County Commission"
    # An item with no debate has no page of its own: it opens its meeting.
    assert (routine["decision_url"], routine["event_decision_id"], routine["meeting_url"]) == (None, None, "/meetings/7")
    # An Open Publica vote opens our page for that meeting, debated or not, and credits Open Publica.
    assert (vote["decision_url"], vote["meeting_url"]) == (None, "/meetings/openpublica/op1")
    assert vote["source_url"] == "https://example.org/m/op1" and vote["meeting_name"] == "City Council"
    assert (contested_vote["decision_url"], contested_vote["event_decision_id"]) == (None, None)
    assert contested_vote["meeting_name"] is None  # "Default View" is a portal's page, not a body
    assert [d["outcome"] for d in body["on_topic"]] == ["Approved", "Approved", "Approved", "Failed"]
    # A vote only when both counts are on record.
    assert [(d["vote_yes"], d["vote_no"]) for d in body["on_topic"]] == [(7, 0), (None, None), (5, 1), (2, 3)]
    # #1320: who supported it (an official by name and title, a resident First L.), no opposition recorded.
    assert [{k: p[k] for k in ("name", "role", "kind")} for p in debated["supported_by"]] == [
        {"name": "Lee Busby", "role": "Councilor", "kind": "official"},
        {"name": "Scott H.", "role": None, "kind": "resident"},
    ]
    # #1386: each person says how we know (AI held_by slugs: never high without a roster match).
    assert [p["attribution_method"] for p in debated["supported_by"]] == ["ai_extraction_held_by", "ai_extraction_held_by"]
    assert debated["opposition_recorded"] is False
    assert conn.calls[0][1] == (100005, "AL", None)


def test_a_topics_own_off_rules_move_a_decision_to_in_passing(get, monkeypatch):
    table = [_decided("d2", "Prohibiting felons from possessing firearms"), _decided("d3", "Firearms training range repair", meeting_date="2026-05-01")]
    mention = {
        "decision_id": "d1", "source": "youtube", "contested": True, "headline": SHELBY[0], "decision_statement": SHELBY[1], "outcome": "Sent down",
        "jurisdiction_name": "Shelby County", "state_code": "AL", "state": "Alabama", "event_meeting_id": 8,
        "body_name": "Shelby County Commission", "video_id": "abcdefghijk", "meeting_date": "2026-04-08", "vote_tally": '{"yes": 4}',
        "excerpt": "from the <mark>firearms</mark> training unit",
    }
    body = _decisions(get, monkeypatch, _DecisionConn("guns", table, [mention]))
    assert (body["total"], body["on_topic_total"], body["in_passing_total"]) == (3, 1, 2)
    assert [d["decision_id"] for d in body["on_topic"]] == ["d2"]
    assert [d["decision_id"] for d in body["in_passing"]] == ["d3", "d1"]  # newest first, both kinds together
    off = body["in_passing"][1]
    assert off["meeting_url"] == "/meetings/8" and off["video_url"] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert off["meeting_name"] == "Shelby County Commission" and off["meeting_date"] == "2026-04-08"
    assert (off["vote_yes"], off["vote_no"]) == (None, None)  # one count alone is not a vote
    # A topic with no rules of its own keeps every row of the table.
    assert _decisions(get, monkeypatch, _DecisionConn("solar-farms", table, []))["on_topic_total"] == 2


def test_decisions_page_keeps_the_totals_and_an_empty_place_is_empty(get, monkeypatch):
    table = [_decided(f"d{i}", "Firearms ordinance") for i in range(5)]
    body = _decisions(get, monkeypatch, _DecisionConn("guns", table, []), {"limit": 2, "offset": 4})
    assert [d["decision_id"] for d in body["on_topic"]] == ["d4"] and body["on_topic_total"] == 5
    empty = _decisions(get, monkeypatch, _DecisionConn("guns", [], []), {"state": "al", "city": "Nowhere"})
    assert (empty["total"], empty["on_topic"], empty["in_passing"]) == (0, [], [])


def test_data_centers_count_as_their_own_page_counts_them():
    """That table also holds votes tied to a data center comment; /api/data-centers/decisions calls those in passing."""
    assert classify_recorded("data-centers", "Approved Item 4B")[0] == "in_passing"
    assert classify_recorded("data-centers", "Data center moratorium adopted")[0] == "on_topic"
    assert classify_recorded("pickleball", "Pickleball membership fees approved")[0] == "on_topic"


# --- two people with the same "First L." (#3002) -------------------------------------------------------------------------


def test_same_name_people_count_twice_and_stay_apart(get):
    rows = [
        _row(video_id="v9", topic_transcript_link_id="t9", public_stance="against", public_position="oppose_local_choice",
             speaker_kind="resident", speaker_display_name="Amy Nolan", speaker_role="Resident",
             commenters=["John S.", "John S. (2nd speaker)", "John S."], commenter_count=2, said_rank=0),
    ]
    r = get(_Conn(rows, COUNTS), "/api/topics/100002/meetings", {"state": "ga", "limit": 8})
    assert r.status_code == 200, r.text
    a = r.json()["items"][0]
    assert a["commenters"] == ["John S.", "John S. (2nd speaker)"] and a["commenter_count"] == 2


def test_same_name_label_keeps_first_l_only():
    from api.routes.topics import commenter_names

    # a full surname is still cut to its initial; the label survives
    assert commenter_names(["Johnathan Smith (3rd speaker)", "John S. (12th speaker)"]) == [
        "Johnathan S. (3rd speaker)", "John S. (12th speaker)"]


def test_people_are_counted_by_speaker_key_not_display_name():
    from api.routes import data_centers, topics

    assert "count(DISTINCT c.speaker_key)" in topics._SAID_CTE_TMPL
    assert "count(DISTINCT c.speaker_display_name)" not in topics._SAID_CTE_TMPL
    assert "count(DISTINCT c.speaker_id)" in data_centers.MENTION_SPEAKER_SQL
    assert "count(DISTINCT c.speaker_display_name)" not in data_centers.MENTION_SPEAKER_SQL


def test_legacy_said_sql_counts_by_name_for_an_older_serving_copy():
    from api.routes.topics import said_sql

    for q in said_sql(None, None, legacy=True):
        assert "speaker_key" not in q and "same_name_number" not in q
        assert "count(DISTINCT c.speaker_display_name)" in q


def test_commenters_join_a_school_filtered_scope_built_once():
    """#4526: the school-board filters on the scope run once, in a materialized step, not once per comment row.
    Joined straight to the scope, the planner expected one comment and re-ran both regexes over every link per comment
    (5 M checks, 30 s for short-term rentals)."""
    from api.routes.topics import said_sql

    for legacy in (False, True):
        for q in said_sql(None, None, legacy):
            com = q[q.index("    com AS ("):q.index("    said AS MATERIALIZED (")]
            assert "com_scope AS MATERIALIZED" in q
            assert "JOIN com_scope sc ON sc.video_id = c.video_id" in com
            assert "sc.jurisdiction_name" not in com and "sc.event_title" not in com
            scope = q[q.index("com_scope AS MATERIALIZED"):q.index("    com AS (")]
            assert "sc.jurisdiction_name" in scope and "sc.event_title" in scope
            # #5615: and only for the meetings that have a comment on the topic.
            assert "FROM com_met sc" in scope


def test_the_first_page_and_its_counts_come_from_one_read(get):
    """#5615: two queries each read every meeting on the topic, so the first page took twice as long as it had to."""
    conn = _Conn([_row()], COUNTS)
    body = get(conn, "/api/topics/100002/meetings", {"state": "ga", "limit": 8}).json()
    reads = [s for s, _ in conn.calls if "scoped AS (" in s]
    assert len(reads) == 1 and "tally AS (" in reads[0]
    assert body["total"] == 3 and body["position_counts"]["silent"] == 2

    conn = _Conn([_row()], COUNTS)
    body = get(conn, "/api/topics/100002/meetings", {"state": "ga", "limit": 8, "offset": 8}).json()
    assert body["total"] == 3 and body["position_counts"] is None  # a later page has the total only
    assert not any("tally AS (" in s for s, _ in conn.calls)


def test_the_headline_is_looked_up_for_the_page_only():
    for q in topics.said_sql(None):
        page, last = q.rsplit("LIMIT $4 OFFSET $5", 1)
        assert "meeting_headline" in last and "meeting_headline" not in page


def test_a_scope_with_no_meetings_counts_zero():
    counts, items = topics.split_tally([])
    assert items == [] and set(counts) == set(COUNTS) and not any(counts.values())
