"""GET /api/topics/{topic}/question-readings (#3077): the checked Claude reads per county or state, and the topic's
question list.

The DB layer is mocked; rows are test stand-ins shaped like the marts, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI, HTTPException

from api.routes import topic_question_readings as tqr

PATH = "/api/topics/{}/question-readings"
QUESTIONS = [
    {
        "proposition_slug": "data-centers.p1-moratorium",
        "label": "pause new data centers",
    },
    {
        "proposition_slug": "data-centers.p2-siting",
        "label": "allow a data center at the proposed location",
    },
    {
        "proposition_slug": "data-centers.p3-incentives",
        "label": "give a data center a tax break",
    },
]


class _Conn:
    def __init__(
        self,
        *,
        topic=None,
        questions=None,
        sided=None,
        areas=None,
        found=0,
        quotes=None,
        error=None,
    ):
        self.topic = (
            topic if topic is not None else {"topic_id": 7, "query_id": "data-centers"}
        )
        self.questions = QUESTIONS if questions is None else questions
        self.sided = sided or []
        self.areas = areas or []
        self.found = found
        self.quotes = quotes or []
        self.error = error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        if self.error:
            raise self.error
        return self.topic or None

    async def fetchval(self, sql: str, *params: Any):
        return self.found

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "FROM topic_question" in sql:
            return self.questions
        if sql is tqr._SIDED_SQL:
            return self.sided
        if sql is tqr._AREAS_SQL:
            return self.areas
        if sql is tqr._QUOTES_SQL:
            return self.quotes
        raise AssertionError(sql)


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
    def _get(conn: _Conn, topic: str = "data-centers", **params: Any) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(tqr, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(tqr.router, prefix="/api")

        async def go():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://t"
            ) as c:
                return await c.get(PATH.format(topic), params=params)

        return asyncio.run(go())

    return _get


def _area(area_id: str, **counts: Any) -> dict[str, Any]:
    row = {
        "area_id": area_id,
        "governments": ["Town A", None],
        "loaded_at": datetime(2026, 12, 10, 12, 0),
    }
    row.update(counts)
    return row


SLUGS = [q["proposition_slug"] for q in QUESTIONS]


def test_pick_question_defaults_to_most_sides_then_all() -> None:
    assert tqr.pick_question(
        None, SLUGS, {"data-centers.p2-siting": 5, "data-centers.p1-moratorium": 2}
    ) == (
        "data-centers.p2-siting",
        "most_sides",
    )
    # A tie goes to the menu's order.
    assert tqr.pick_question(
        None, SLUGS, {"data-centers.p3-incentives": 2, "data-centers.p1-moratorium": 2}
    )[0] == ("data-centers.p1-moratorium")
    assert tqr.pick_question(None, SLUGS, {}) == ("all", "no_sides")
    assert tqr.pick_question("all", SLUGS, {}) == ("all", "explicit")
    with pytest.raises(HTTPException) as e:
        tqr.pick_question("traffic-safety.p1-speed", SLUGS, {})
    assert e.value.status_code == 422


def test_counties_of_a_state_with_the_default_question(get) -> None:
    conn = _Conn(
        sided=[{"proposition_slug": "data-centers.p2-siting", "sided": 5}],
        areas=[
            _area(
                "01073",
                meetings_read=10,
                meetings_found=30,
                public_for=1,
                public_against=2,
                public_both=1,
                votes_passed=3,
            ),
            _area("01001", meetings_read=2, meetings_found=4),
            _area(None, meetings_read=1, meetings_found=1, public_against=1),
        ],
        found=93,
        quotes=[
            {
                "area_id": "01073",
                "video_id": "v1",
                "start_seconds": 61,
                "proposition_slug": "data-centers.p2-siting",
                "side": "against",
                "speaker_group": "public",
                "speaker_display": "Jane D.",
                "quote": "Not here.",
            },
        ],
    )
    r = get(conn, state="al")
    assert r.status_code == 200, r.text
    d = r.json()
    assert (
        d["area_level"] == "county"
        and d["state_code"] == "AL"
        and d["state"] == "Alabama"
    )
    assert d["available"] is True and d["topic_id"] == 7
    assert (
        d["question"] == "data-centers.p2-siting"
        and d["default_reason"] == "most_sides"
    )
    assert d["question_label"] == "allow a data center at the proposed location"
    assert d["sides_comparable"] is True
    assert [q["slug"] for q in d["questions"]] == SLUGS
    assert [a["area_id"] for a in d["areas"]] == ["01073", "01001"]
    top = d["areas"][0]
    assert top["public_against"] == 2 and top["governments"] == ["Town A"]
    assert top["votes_passed"] is None, "votes belong to all questions only"
    assert (
        top["quotes"][0]["speaker_display"] == "Jane D."
        and top["quotes"][0]["start_seconds"] == 61
    )
    assert d["unplaced"]["meetings_read"] == 1 and d["unplaced"]["public_against"] == 1
    assert d["totals"]["meetings_read"] == 13 and d["totals"]["meetings_found"] == 93
    assert d["loaded_at"].startswith("2026-12-10")
    areas_call = next(p for s, p in conn.calls if s is tqr._AREAS_SQL)
    assert areas_call == (7, "AL", "data-centers.p2-siting")


def test_states_on_the_national_map_under_all(get) -> None:
    conn = _Conn(
        areas=[_area("AL", meetings_read=38, votes_passed=2, votes_failed=1)], found=120
    )
    d = get(conn, question="all").json()
    assert d["area_level"] == "state" and d["state_code"] is None
    assert (
        d["question"] == "all"
        and d["default_reason"] == "explicit"
        and d["sides_comparable"] is False
    )
    assert d["areas"][0]["name"] == "Alabama" and d["areas"][0]["votes_passed"] == 2
    assert d["totals"]["votes_failed"] == 1
    quotes_call = next(p for s, p in conn.calls if s is tqr._QUOTES_SQL)
    assert quotes_call == (7, None, "all", SLUGS)


def test_a_question_from_another_topic_is_422(get) -> None:
    assert get(_Conn(), question="traffic-safety.p1-speed").status_code == 422


def test_unknown_topic_is_404(get) -> None:
    assert get(_Conn(topic={}), topic="nope").status_code == 404


def test_a_topic_without_read_questions_is_empty(get) -> None:
    d = get(_Conn(questions=[])).json()
    assert d["available"] is False and d["areas"] == [] and d["questions"] == []
    assert (
        get(_Conn(questions=[]), question="data-centers.p2-siting").status_code == 422
    )


def test_unpublished_reads_are_unavailable_not_an_error(get) -> None:
    d = get(
        _Conn(
            error=asyncpg.exceptions.UndefinedTableError(
                "relation topic_question does not exist"
            )
        )
    ).json()
    assert d["available"] is False and d["areas"] == []


def test_a_database_failure_is_503(get) -> None:
    assert get(_Conn(error=RuntimeError("boom"))).status_code == 503


def test_registered_in_both_apps() -> None:
    for name in ("api/main.py", "api/app.py"):
        text = Path(name).read_text(encoding="utf-8")
        assert "topic_question_readings_routes.router" in text, name
