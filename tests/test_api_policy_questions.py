"""GET /api/policy-question: the moratorium outcome family (#483) and scoped counts (#499)."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import policy_questions

QID = "f7001f99695ccecb1e8df4ab0ee721fd"


class _Conn:
    """Fake asyncpg connection: returns canned rows, dispatched on the SQL it is sent."""

    def __init__(
        self,
        row: dict[str, Any] | None = None,
        rows: list[dict[str, Any]] | None = None,
        counts: dict[str, Any] | None = None,
        money: list[dict[str, Any]] | None = None,
        topic: dict[str, Any] | None = None,
        discussion: int = 0,
        trend: list[dict[str, Any]] | None = None,
        outcome_counts: dict[str, Any] | None = None,
    ):
        self.row, self.rows = row, rows or []
        self.counts, self.money, self.topic, self.discussion = counts, money or [], topic, discussion
        self.trend, self.outcome_counts = trend or [], outcome_counts
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def params_for(self, needle: str) -> tuple[Any, ...]:
        return next(p for sql, p in self.calls if needle in sql)

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "date_trunc('quarter'" in sql:
            return self.trend
        if "item_interestingness" in sql:
            return self.money
        return self.rows

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "count(*) filter" in sql:
            return self.outcome_counts if params[3] is not None else self.counts
        if "civicsearch_topic" in sql:
            return self.topic
        return self.row

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.discussion


class _Acquire:
    def __init__(self, conn: _Conn):
        self.conn = conn

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *_: Any) -> None:
        return None


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(policy_questions, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(policy_questions.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _get


def _detail_row(**overrides: Any) -> dict[str, Any]:
    row = dict(
        question_id=QID, canonical_text="Should we allow new data centers?", topic_code=None,
        primary_theme="economic_development", cofog_code=None, scope="local", status="active",
        first_seen=None, instances_total=4, decisions_total=4, bills_total=0, jurisdictions_total=4,
        jurisdictions_approved=1, states_total=2, approved_count=1, denied_count=1, deferred_count=0,
        moratorium_count=2, other_count=0, is_featured=True, display_order=1,
        money_total=0, money_share=0, talk_share=0,
    )
    row.update(overrides)
    return row


def test_list_projects_moratorium_count() -> None:
    assert "moratorium_count" in policy_questions._LIST_COLS


def test_summary_defaults_moratorium_count_to_zero() -> None:
    assert policy_questions.PolicyQuestionSummary(question_id=QID).moratorium_count == 0
    assert policy_questions.RollupOut().moratorium_count == 0


_COUNT_KEYS = (
    "instances_total", "decisions_total", "bills_total", "jurisdictions_total",
    "jurisdictions_approved", "states_total", "approved_count", "denied_count",
    "deferred_count", "moratorium_count", "other_count",
)


def _counts(**overrides: int) -> dict[str, int]:
    c = {k: v for k, v in _detail_row().items() if k in _COUNT_KEYS}
    c.update(overrides)
    return c


def test_detail_returns_moratorium_in_rollup_and_summary(get) -> None:
    body = get(_Conn(row=_detail_row(), counts=_counts()), f"/api/policy-question/{QID}").json()
    assert body["moratorium_count"] == 2
    assert body["rollup"]["moratorium_count"] == 2
    assert body["rollup"]["approved_count"] == 1 and body["rollup"]["denied_count"] == 1


def test_detail_without_moratorium_count_reads_zero(get) -> None:
    counts = _counts()
    counts.pop("moratorium_count")
    body = get(_Conn(row=_detail_row(), counts=counts), f"/api/policy-question/{QID}").json()
    assert body["moratorium_count"] == 0 and body["rollup"]["moratorium_count"] == 0


# ── #499: scoped header counts ──


def test_detail_without_filter_is_national(get) -> None:
    conn = _Conn(row=_detail_row(), counts=_counts())
    body = get(conn, f"/api/policy-question/{QID}").json()
    assert body["scope"] == {"level": "national", "state_code": None, "city": None}
    assert body["question_scope"] == "local"
    # National: the scope params are null, so every row counts.
    assert conn.params_for("count(*) filter") == (QID, None, None, None)


def test_detail_state_scope_recomputes_counts(get) -> None:
    # WA has no decisions: every count is the scoped zero, not the national rollup.
    conn = _Conn(row=_detail_row(), counts=_counts(**{k: 0 for k in _COUNT_KEYS}), discussion=3)
    body = get(conn, f"/api/policy-question/{QID}", {"state": "wa"}).json()
    assert body["scope"] == {"level": "state", "state_code": "WA", "city": None}
    assert conn.params_for("count(*) filter") == (QID, "WA", None, None)
    assert body["instances_total"] == 0 and body["jurisdictions_total"] == 0
    assert body["rollup"]["moratorium_count"] == 0 and body["rollup"]["approved_count"] == 0
    assert body["money_total"] == 0 and body["money_sources"] == []
    assert body["discussion_meeting_count"] == 3
    assert conn.params_for("question_transcript_link") == (QID, "WA", None)


def test_detail_full_state_name_and_city_scope(get) -> None:
    conn = _Conn(row=_detail_row(), counts=_counts())
    body = get(conn, f"/api/policy-question/{QID}", {"state": "Georgia", "city": " DeKalb "}).json()
    assert body["scope"] == {"level": "city", "state_code": "GA", "city": "DeKalb"}
    assert conn.params_for("count(*) filter") == (QID, "GA", "%DeKalb%", None)


def test_detail_counts_come_from_outcome_family_column() -> None:
    sql = policy_questions._SCOPED_COUNTS_SQL
    for fam in ("approved", "denied", "deferred", "moratorium", "other"):
        assert f"qi.outcome_family = '{fam}'" in sql
    assert "public.question_instance" in sql


def test_detail_money_total_is_sum_of_listed_sources(get) -> None:
    money = [dict(event_decision_id="d1", title="Data Center Regulations and Baseline Assessment Deferred",
                  jurisdiction_name="DeKalb County", state_code="GA", outcome_family="deferred",
                  occurred_at=None, net_dollar_impact=15000.0)]
    body = get(_Conn(row=_detail_row(money_total=99999), counts=_counts(), money=money),
               f"/api/policy-question/{QID}").json()
    # Traceable: the figure is the sum of the rows returned with it, not the mart constant.
    assert body["money_total"] == 15000
    assert body["money_sources"][0]["event_decision_id"] == "d1"


def test_detail_links_topic_named_like_an_alias(get) -> None:
    body = get(_Conn(row=_detail_row(), counts=_counts(), topic={"topic_id": 100001, "topic_name": "Data centers"}),
               f"/api/policy-question/{QID}").json()
    assert body["topic_id"] == 100001 and body["topic_name"] == "Data centers"


def test_instances_filter_by_scope_and_outcome(get) -> None:
    conn = _Conn(rows=[dict(instance_id="i1", source_type="local_decision", source_id="d1",
                            state_code="AL", outcome_normalized="moratorium", outcome_family="moratorium")])
    body = get(conn, f"/api/policy-question/{QID}/instances", {"state": "AL", "outcome": "moratorium"}).json()
    assert body[0]["outcome_family"] == "moratorium"
    sql, params = conn.calls[0]
    assert "qi.outcome_family = $4" in sql
    assert params[:4] == (QID, "AL", None, "moratorium")


def test_instances_reject_unknown_outcome(get) -> None:
    assert get(_Conn(), f"/api/policy-question/{QID}/instances", {"outcome": "won"}).status_code == 422


# ── #499: meetings carry their evidence, newest first ──


def test_meetings_carry_evidence_and_jump_url(get) -> None:
    rows = [dict(video_id="abc", event_title="City Council", event_date="2026-11-02", state_code="WA",
                 video_url="https://www.youtube.com/watch?v=abc", n_alias_hits=1,
                 evidence="a new <mark>data</mark> <mark>center</mark> proposal", start_seconds=754.2),
            dict(video_id="def", event_title="Planning", event_date="2026-10-01", state_code="WA",
                 video_url="https://www.youtube.com/watch?v=def", n_alias_hits=2,
                 evidence="<mark>hyperscale</mark> campus", start_seconds=None)]
    conn = _Conn(rows=rows)
    body = get(conn, f"/api/policy-question/{QID}/meetings", {"state": "WA", "limit": 2, "offset": 2}).json()
    assert body[0]["evidence"].startswith("a new <mark>data</mark>")
    assert body[0]["jump_url"] == "https://www.youtube.com/watch?v=abc&t=754s"
    assert body[1]["jump_url"] is None  # untimed transcript: no fake jump time
    assert conn.calls[0][1] == (QID, "WA", None, 2, 2)


def test_meetings_sort_newest_first_with_future_dates_last() -> None:
    sql = policy_questions._MEETINGS_SQL
    order = sql[sql.index("order by"):]
    assert order.index("l.event_date > current_date") < order.index("l.event_date desc") < order.index("n_alias_hits desc")


def test_list_passes_moratorium_count_through(get) -> None:
    rows = [dict(question_id=QID, canonical_text="Should we allow new data centers?", moratorium_count=5,
                 instances_total=25, jurisdictions_total=15, jurisdictions_approved=3,
                 is_featured=True, display_order=1)]
    body = get(_Conn(rows=rows), "/api/policy-question/", {"featured": "true"}).json()
    assert body[0]["moratorium_count"] == 5


# ── #508: readable instance rows, scoped trend, outcome summary ──


def _instance_row(**overrides: Any) -> dict[str, Any]:
    row = dict(
        instance_id="i1", source_type="local_decision", source_id="d1", state_code="AL",
        jurisdiction_name="Auburn", city=None, outcome_raw="approved", outcome_normalized="approved",
        outcome_family="approved", occurred_at="2026-06-05", assign_score=0.9,
        event_decision_id="d1", headline="Data Center Expansion Approved at 1571 West Samford Avenue",
        place_label="1571 West Samford Ave, Auburn, AL", company_mentions="[]", nearby_sites="[]",
    )
    row.update(overrides)
    return row


def test_instances_carry_headline_place_company_and_nearby_sites(get) -> None:
    mentions = '[{"operator_name": "Amazon", "matched_text": "Amazon Web Services", ' \
               '"evidence": "a lease with <mark>Amazon Web Services</mark>"}]'
    sites = '[{"data_center_site_id": "s1", "site_name": "Meta Montgomery", "owner": "Meta"}]'
    conn = _Conn(rows=[_instance_row(company_mentions=mentions, nearby_sites=sites)])
    body = get(conn, f"/api/policy-question/{QID}/instances").json()
    item = body[0]
    assert item["event_decision_id"] == "d1"
    assert item["headline"].startswith("Data Center Expansion Approved")
    assert item["place_label"] == "1571 West Samford Ave, Auburn, AL"
    assert item["company_names"] == ["Amazon"]
    assert item["company_mentions"][0]["matched_text"] == "Amazon Web Services"
    assert "<mark>Amazon Web Services</mark>" in item["company_evidence"]
    assert item["nearby_sites"] == [{"data_center_site_id": "s1", "site_name": "Meta Montgomery", "owner": "Meta"}]


@pytest.mark.parametrize(
    ("headline", "statement", "label", "shown"),
    [
        # The headline's own address is masked, so the field beside it must not give it back (#5529).
        ("Rezoning of 1 Test Street approved", None, "1 Test Street, Testville, AL", False),
        ("Variance for a fence approved", None, "1 Test Street, Testville, AL", False),
        (None, None, "1 Test Street, Testville, AL", False),
        # The headline names a business, and the decision's own sentence says the address is a home (#5543).
        (
            "Data center rezoning approved for Test Tech Inc",
            "The permit for the house at 1 Test Street was approved.", "1 Test Street, Testville, AL", False,
        ),
        # The headline is served with this very address, unless the decision's sentence hides it. Another address isn't it.
        ("Data center expansion approved at 1 Test Street", None, "1 Test St, Testville, AL", True),
        ("Data center expansion approved at 1 Test Street", "The house at 1 Test Street was discussed.", "1 Test St, Testville, AL", False),
        ("Data center expansion approved at 1 Test Court", None, "1 Test Street, Testville, AL", False),
        ("Data center expansion approved at 11 Test Street", None, "1 Test Street, Testville, AL", False),
        # A business's address, and a road or a crossing without a house number.
        ("Data center rezoning approved for Test Tech Inc", None, "1 Test Street, Testville, AL", True),
        ("Variance for a fence approved", None, "Test Street, Testville, AL", True),
        ("Sidewalk repairs approved", "The house at 1 Test Street was discussed.", "Test Street and 9th Avenue, Testville, AL", True),
        ("Sidewalk repairs approved", None, None, False),
    ],
)  # fmt: skip
def test_instances_never_show_an_address_the_filter_hides_beside_the_headline(get, headline, statement, label, shown) -> None:
    row = _instance_row(headline=headline, decision_statement=statement, place_label=label)
    r = get(_Conn(rows=[row]), f"/api/policy-question/{QID}/instances")
    assert r.json()[0]["place_label"] == (label if shown else None)
    assert shown or not label or label not in r.text
    assert "decision_statement" not in r.text


def test_instances_label_a_company_named_in_the_meeting_and_link_to_it(get) -> None:
    # #525: a passage of the decision's own meeting; the link is the recording at the passage's moment.
    mentions = (
        '[{"operator_name": "Hillwood", "matched_text": "Hillwood", '
        '"evidence": "on behalf of <mark>Hillwood</mark>. Um, Hillwood is a national developer", '
        '"evidence_source": "meeting_passage", "start_seconds": 2082.079, '
        '"video_url": "https://www.youtube.com/watch?v=LGJDZSrSoBU"},'
        ' {"operator_name": "Amazon", "matched_text": "Amazon", "evidence": "<mark>Amazon</mark> lease", '
        '"evidence_source": "decision_text", "start_seconds": null, "video_url": null}]'
    )
    item = get(_Conn(rows=[_instance_row(company_mentions=mentions)]),
               f"/api/policy-question/{QID}/instances").json()[0]
    by_name = {m["operator_name"]: m for m in item["company_mentions"]}
    assert by_name["Hillwood"]["evidence_source"] == "meeting_passage"
    assert by_name["Hillwood"]["start_seconds"] == 2082.079
    assert by_name["Hillwood"]["jump_url"] == "https://www.youtube.com/watch?v=LGJDZSrSoBU&t=2082s"
    assert "<mark>Hillwood</mark>" in by_name["Hillwood"]["evidence"]
    # the decision's own text has no recording link, and the raw video_url is not exposed
    assert by_name["Amazon"]["evidence_source"] == "decision_text" and by_name["Amazon"]["jump_url"] is None
    assert "video_url" not in by_name["Hillwood"]


def test_untimed_meeting_mention_links_to_the_recording_without_a_time(get) -> None:
    mentions = ('[{"operator_name": "Hillwood", "matched_text": "Hillwood", "evidence": "<mark>Hillwood</mark>", '
                '"evidence_source": "meeting_passage", "start_seconds": null, '
                '"video_url": "https://www.youtube.com/watch?v=abc"}]')
    item = get(_Conn(rows=[_instance_row(company_mentions=mentions)]),
               f"/api/policy-question/{QID}/instances").json()[0]
    assert item["company_mentions"][0]["jump_url"] == "https://www.youtube.com/watch?v=abc"
    assert item["company_mentions"][0]["start_seconds"] is None  # no fake time


def test_instances_company_mentions_read_the_meeting_passage_link() -> None:
    sql = policy_questions._INSTANCES_SQL
    assert "m.evidence_source" in sql and "public.data_center_meeting_mention" in sql


def test_instances_without_context_are_empty_not_invented(get) -> None:
    conn = _Conn(rows=[_instance_row(source_type="state_bill", event_decision_id=None, headline=None,
                                     place_label=None, company_mentions=None, nearby_sites=None)])
    item = get(conn, f"/api/policy-question/{QID}/instances").json()[0]
    assert item["place_label"] is None and item["headline"] is None
    assert item["company_names"] == [] and item["company_evidence"] is None
    assert item["nearby_sites"] == []


def test_instances_context_comes_from_the_dbt_marts() -> None:
    sql = policy_questions._INSTANCES_SQL
    for mart in ("public.decision_place_label", "public.decision_company_mention",
                 "public.decision_nearby_data_center_site", "public.event_decision"):
        assert mart in sql


def test_instances_recent_order(get) -> None:
    conn = _Conn(rows=[])
    get(conn, f"/api/policy-question/{QID}/instances", {"order": "recent"})
    assert "qi.occurred_at desc" in conn.calls[0][0]
    get(conn, f"/api/policy-question/{QID}/instances")
    assert "qi.assign_score desc" in conn.calls[1][0]


def test_detail_trend_and_dates_follow_the_scope(get) -> None:
    trend = [dict(quarter_start="2026-04-01", instances=10, money=0.0)]
    counts = _counts(first_occurred_at="2026-05-28", last_occurred_at="2026-06-10")
    conn = _Conn(row=_detail_row(), counts=counts, trend=trend)
    body = get(conn, f"/api/policy-question/{QID}", {"state": "GA"}).json()
    assert conn.params_for("date_trunc('quarter'") == (QID, "GA", None, None)
    assert body["trend"] == [{"quarter_start": "2026-04-01", "instances": 10, "money": 0.0}]
    assert body["rollup"]["first_occurred_at"] == "2026-05-28"
    assert body["outcome"] is None and body["outcome_rollup"] is None


def test_scoped_counts_use_instance_occurred_at_not_extraction_time() -> None:
    """#4191: first/last seen come from question_instance.occurred_at (meeting/action date)."""
    sql = policy_questions._SCOPED_COUNTS_SQL
    assert "min(qi.occurred_at)::date" in sql
    assert "max(qi.occurred_at)::date" in sql
    assert "extracted_at" not in sql


def test_detail_first_last_occurred_at_are_meeting_or_action_dates(get) -> None:
    """#4191: API rollup dates are decision/meeting dates (warehouse supplies them)."""
    # Meeting 2025-03-15, extracted months later — warehouse already stores meeting day.
    counts = _counts(first_occurred_at="2025-03-15", last_occurred_at="2025-06-10")
    body = get(_Conn(row=_detail_row(), counts=counts), f"/api/policy-question/{QID}").json()
    assert body["rollup"]["first_occurred_at"] == "2025-03-15"
    assert body["rollup"]["last_occurred_at"] == "2025-06-10"


def test_detail_outcome_adds_outcome_rollup_and_keeps_all_family_rollup(get) -> None:
    outcome_counts = _counts(instances_total=5, decisions_total=5, jurisdictions_total=3, states_total=2,
                             approved_count=5, denied_count=0, moratorium_count=0)
    conn = _Conn(row=_detail_row(), counts=_counts(), outcome_counts=outcome_counts)
    body = get(conn, f"/api/policy-question/{QID}", {"outcome": "approved"}).json()
    assert body["outcome"] == "approved"
    assert body["outcome_rollup"]["instances_total"] == 5
    assert body["rollup"]["instances_total"] == 4  # the header's all-family counts are unchanged
    params = [p for sql, p in conn.calls if "count(*) filter" in sql]
    assert (QID, None, None, None) in params and (QID, None, None, "approved") in params
