"""#5567: the routes behind /what-people-say. ``GET /api/meeting-quotes`` (one topic's quotes, by question and side),
``GET /api/data-centers/comment-meetings`` (the meetings behind one concern or company) and question-readings'
``sides_by_question``.

The pool is faked; no database. The queries were run by hand against the local warehouse (the PR says what they gave).
"""

from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from datetime import date

import httpx
import pytest

import api.privacy_redaction as pr
import api.routes.data_center_comments as dcc
import api.routes.data_center_drill as drill
import api.routes.meeting_quotes as mq
import api.routes.topic_question_readings as tqr
from api.main import app
from api.routes.data_centers import build_scope


@pytest.fixture(autouse=True)
def _plain(monkeypatch):
    """No response cache, and no officials read from a database."""
    from core_lib.http.response_cache import ResponseCacheMiddleware

    async def nothing():
        return None

    monkeypatch.setattr(ResponseCacheMiddleware, "_cacheable_request", lambda self, scope: False)
    monkeypatch.setattr(pr, "ensure_officials", nothing)


class Conn:
    def __init__(self, rows=None, topic=None, totals=None, error=None):
        self.rows, self.topic, self.totals, self.error = rows or [], topic, totals, error
        self.calls: list[tuple[str, tuple]] = []

    async def fetchrow(self, sql, *a):
        return self.topic

    async def fetch(self, sql, *a):
        self.calls.append((sql, a))
        assert len(set(re.findall(r"\$(\d+)", sql))) == len(a), sql
        if self.error:
            raise self.error
        return [self.totals] if self.totals is not None and "LIMIT" not in sql else self.rows


def _get(monkeypatch, module, conn, path, **params):
    class Pool:
        @asynccontextmanager
        async def acquire(self):
            yield conn

    async def pool():
        return Pool()

    monkeypatch.setattr(module, "get_db_pool", pool)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


TOPIC = {"topic_id": 100004, "query_id": "test-cameras", "name": "Test cameras"}


def _quote(n: int, question: str, side: str, text: str, total: int = 1, **extra) -> dict:
    return {
        "meeting_reading_side_id": f"side-{n}",
        "quote": text,
        "side": side,
        "speaker_group": "public",
        "proposition_slug": question,
        "question_label": f"should we {question}",
        "for_label": "Wants the cameras",
        "against_label": "Against the cameras",
        "jurisdiction_id": "testville_0100001",
        "jurisdiction_name": "Testville",
        "state_code": "AL",
        "meeting_date": date(2026, 12, 7),
        "video_id": f"vid{n:08d}",
        "start_seconds": 60 + n,
        "side_total": total,
        **extra,
    }


ROWS = [
    _quote(1, "one-side", "against", "I ask the council to vote no on the cameras here.", total=9),
    _quote(2, "two-sides", "against", "We were never told how long the pictures are kept.", total=4),
    _quote(3, "two-sides", "for", "The cameras helped the department close two cases.", total=1),
]


# ── The topic's quotes ───────────────────────────────────────────────────────────────────────────────────────────────


def test_quotes_are_grouped_by_question_and_side_with_both_sides_first(monkeypatch) -> None:
    conn = Conn(ROWS, TOPIC)
    r = _get(monkeypatch, mq, conn, "/api/meeting-quotes", topic="test-cameras", state="al", limit=5)
    assert r.status_code == 200
    body = r.json()
    assert (body["topic_name"], body["state_code"], body["state"], body["reason"]) == (
        "Test cameras", "AL", "Alabama", None,
    )  # fmt: skip
    # The question with both sides leads, though the other has more quotes on record.
    assert [q["proposition_slug"] for q in body["questions"]] == ["two-sides", "one-side"]
    both, one = body["questions"]
    assert (both["for_total"], both["against_total"]) == (1, 4)
    assert both["for_quotes"][0]["side_label"] == "Wants the cameras"
    assert both["against_quotes"][0]["side_label"] == "Against the cameras"
    assert both["for_quotes"][0]["meeting_date"] == "2026-12-07" and both["for_quotes"][0]["start_seconds"] == 63
    # A question with one side is kept, and says the other side has none.
    assert (one["for_total"], one["for_quotes"], one["against_total"]) == (0, [], 9)
    assert conn.calls == [(mq.TOPIC_SQL, (100004, "AL", 5, None))]


def test_the_topic_query_keeps_every_rule_homes_row_has() -> None:
    """The dates and the privacy, place and safety rules are the same text in both queries, not a copy."""
    rules = mq._SAID_CTES.rstrip()
    assert mq.HOME_SQL.startswith(rules) and mq.TOPIC_SQL.startswith(rules)
    sql = " ".join(mq.TOPIC_SQL.split())
    assert "d.meeting_date IS NOT NULL AND d.meeting_date <= current_date" in sql
    assert "j.jurisdiction_type IN ('city', 'town', 'county')" in sql
    # Newest first, and a meeting's second quote never comes before another meeting's first.
    assert "ORDER BY p.in_meeting, p.meeting_date DESC, p.video_id" in sql


def test_no_speaker_is_named_and_an_unsafe_or_officials_quote_is_left_out(monkeypatch) -> None:
    rows = [
        dict(ROWS[1], speaker_display="Pat Q."),
        dict(ROWS[2], speaker_group="official"),
        _quote(4, "two-sides", "for", "That is bullshit and the council knows it."),
    ]
    body = _get(monkeypatch, mq, Conn(rows, TOPIC), "/api/meeting-quotes", topic="test-cameras").json()
    assert "Pat" not in str(body) and "bullshit" not in str(body)
    assert [(len(q["for_quotes"]), len(q["against_quotes"])) for q in body["questions"]] == [(0, 1)]
    names = {f for m in (mq.TopicQuote, mq.QuestionQuotes) for f in m.model_fields if "name" in f or "speaker" in f}
    assert names == {"jurisdiction_name"}


def test_a_quote_goes_through_the_privacy_filter(monkeypatch) -> None:
    row = _quote(5, "two-sides", "for", "My name is Pat Quill and I want the cameras on our road.")
    body = _get(monkeypatch, mq, Conn([row], TOPIC), "/api/meeting-quotes", topic="test-cameras").json()
    assert "Quill" not in str(body)


def test_no_quotes_unknown_topic_and_a_failed_read_are_three_answers(monkeypatch) -> None:
    empty = _get(monkeypatch, mq, Conn([], TOPIC), "/api/meeting-quotes", topic="test-cameras")
    assert empty.status_code == 200
    assert (empty.json()["questions"], empty.json()["reason"]) == ([], "no quotes yet")
    missing = Conn([], TOPIC, error=mq.asyncpg.exceptions.UndefinedTableError("not there"))
    assert _get(monkeypatch, mq, missing, "/api/meeting-quotes", topic="test-cameras").json()["questions"] == []
    assert _get(monkeypatch, mq, Conn([], None), "/api/meeting-quotes", topic="nope").status_code == 404
    broken = Conn([], TOPIC, error=RuntimeError("connection lost"))
    assert _get(monkeypatch, mq, broken, "/api/meeting-quotes", topic="test-cameras").status_code == 503


# ── The meetings behind one bar ──────────────────────────────────────────────────────────────────────────────────────

BAR = "/api/data-centers/comment-meetings"


def test_the_list_counts_with_the_bars_own_filter() -> None:
    """The bar is count(DISTINCT meeting_speaker_id) over one key of the column, scoped by comment-metrics' _where; the
    list's total is the same count with the same filter."""
    scope = build_scope("GA", None, None)
    bar_sql, bar_params = dcc.build_metric_queries(scope, 2026)["concerns"]
    totals, params, page, page_params = drill.build_comment_meeting_queries(scope, 2026, "concern_keys", "water_use", 10, 0)
    where, where_params = dcc._where(scope, 2026)
    assert where in bar_sql and where in totals and where in page
    assert bar_params == where_params == params[:-1] and params[-1] == "water_use"
    assert "count(DISTINCT meeting_speaker_id)" in bar_sql and "count(DISTINCT meeting_speaker_id)" in totals
    assert page_params == [*params, 10, 0]
    with pytest.raises(ValueError):
        drill.build_comment_meeting_queries(scope, 2026, "possible_minor; drop", "x", 10, 0)


def test_a_possible_minor_is_counted_but_never_linked_to() -> None:
    page = drill.build_comment_meeting_queries(build_scope(None, None, None), None, "concern_keys", "water_use", 5, 0)[2]
    assert "min(start_seconds) FILTER (WHERE $1 = ANY(concern_keys) AND NOT coalesce(possible_minor, true))" in page


def test_the_meetings_come_back_with_counts_and_no_name(monkeypatch) -> None:
    row = {"video_id": "vid00000001", "jurisdiction_name": "Testville", "state_code": "AL",
           "meeting_date": date(2026, 12, 7), "speakers": 3, "speakers_total": 8, "start_seconds": 330.6}  # fmt: skip
    conn = Conn([row], totals={"speakers": 12, "meetings": 5})
    body = _get(monkeypatch, drill, conn, BAR, concern="water_use", state="AL").json()
    assert (body["label"], body["total_speakers"], body["total_meetings"], body["year"]) == ("Water use", 12, 5, "2026")
    assert body["scope"]["state_code"] == "AL"
    assert body["items"] == [{**row, "meeting_date": "2026-12-07"}]
    assert not [f for f in drill.CommentMeeting.model_fields if "speaker_" in f or "quote" in f or "text" in f]


@pytest.mark.parametrize("params", [{}, {"concern": "water_use", "company": "meta"}, {"concern": "not_one"}])
def test_it_asks_for_one_known_key(monkeypatch, params) -> None:
    assert _get(monkeypatch, drill, Conn(), BAR, **params).status_code == 422


# ── Sides by question ────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("sql", [tqr._SIDED_SQL, tqr._SIDED_WINDOW_SQL])
def test_the_sided_queries_give_each_side_and_the_governments(sql) -> None:
    for column in ("AS sided", "AS public_for", "AS public_against", "AS public_both", "AS governments"):
        assert column in sql
    assert "count(DISTINCT jurisdiction_id)" in sql


def test_both_new_paths_are_cached_as_the_routes_beside_them_are() -> None:
    from api.main import response_cache_config

    assert response_cache_config.matches("/api/meeting-quotes") and response_cache_config.matches(BAR)
