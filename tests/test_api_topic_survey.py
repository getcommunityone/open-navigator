"""GET /api/topics/{topic}/survey-map (#3112): one survey measure per topic, by county or state, never filled in."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import topic_survey as ts


class _Conn:
    def __init__(self, measure=None, areas=None, topic=None, missing=False):
        self.measure = measure
        self.areas = areas or []
        self.topic = topic if topic is not None else {"topic_id": 100144, "query_id": "access-to-health-care"}
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if sql is ts._TOPIC_SQL:
            return self.topic
        if sql is ts._MEASURE_SQL:
            return self.measure
        return None

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.areas if sql is ts._AREAS_SQL else []


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ts, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ts.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


# Shapes only: these values are test fixtures, never served.
_MEASURE = {
    "measure_id": "m1", "topic_key": "access-to-health-care", "kind": "experience", "publisher": "Publisher",
    "survey_name": "Survey", "measure_label": "Label", "definition": "Definition", "population": "Adults",
    "unit": "percent", "higher_means": "More", "is_modelled": True, "area_level": "county",
    "period_start": date(2023, 1, 1), "period_end": date(2023, 12, 31), "source_url": "https://example.gov/x",
    "citation_text": "Cite", "fetched_at": datetime(2026, 12, 10, tzinfo=UTC),
}


def _area(**kw) -> dict[str, Any]:
    base = {"jurisdiction_id": "j1", "fips_code": "01001", "state_code": "AL", "state": "Alabama",
            "county_name": "A County", "value_pct": Decimal("1.50"), "ci_low": Decimal("1.00"),
            "ci_high": Decimal("2.00"), "sample_size": None}
    base.update(kw)
    return base


def test_measure_and_areas(monkeypatch) -> None:
    conn = _Conn(measure=_MEASURE, areas=[_area(), _area(jurisdiction_id="j2", fips_code="01003", value_pct=None)])
    r = _get(monkeypatch, conn, "/api/topics/100144/survey-map", {"state": "al"})
    assert r.status_code == 200
    body = r.json()
    assert body["topic_slug"] == "access-to-health-care" and body["state_code"] == "AL"
    assert body["measure"]["period_end"] == "2023-12-31" and body["measure"]["is_modelled"] is True
    assert body["areas"][0]["value_pct"] == 1.5 and body["areas"][1]["value_pct"] is None
    _, params = next(c for c in conn.calls if c[0] is ts._AREAS_SQL)
    assert params == ("m1", "AL")
    _, mparams = next(c for c in conn.calls if c[0] is ts._MEASURE_SQL)
    assert mparams == ("access-to-health-care",)


def test_national_reads_every_area(monkeypatch) -> None:
    conn = _Conn(measure=_MEASURE, areas=[_area()])
    _get(monkeypatch, conn, "/api/topics/access-to-health-care/survey-map")
    _, params = next(c for c in conn.calls if c[0] is ts._AREAS_SQL)
    assert params == ("m1", None)


def test_no_measure_is_null_not_filled(monkeypatch) -> None:
    conn = _Conn(measure=None, topic={"topic_id": 1, "query_id": "traffic-safety"})
    body = _get(monkeypatch, conn, "/api/topics/traffic-safety/survey-map").json()
    assert body["measure"] is None and body["areas"] == [] and body["available"] is True
    assert not any(c[0] is ts._AREAS_SQL for c in conn.calls)


def test_unknown_and_unpublished(monkeypatch) -> None:
    conn = _Conn()
    conn.topic = None
    assert _get(monkeypatch, conn, "/api/topics/nope/survey-map").status_code == 404
    r = _get(monkeypatch, _Conn(missing=True), "/api/topics/x/survey-map")
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["measure"] is None


def test_state_poll_area_carries_its_own_wording(monkeypatch) -> None:
    """#3444: a state opinion poll row carries its pollster, wording, dates and source, because wording differs by state."""
    poll = {**_MEASURE, "measure_id": "p1", "kind": "opinion", "area_level": "state", "is_modelled": False}
    area = _area(
        fips_code="48", state_code="TX", state="Texas", county_name=None, value_pct=Decimal("56.00"), ci_low=None,
        ci_high=None, sample_size=1200, pollster="Pollster", question_text="Question?", population="Voters",
        field_start=date(2026, 6, 5), field_end=date(2026, 6, 12), favor_label="Support", favor_pct=Decimal("29.00"),
        unsure_pct=Decimal("16.00"), poll_url="https://example.edu/poll",
    )
    conn = _Conn(measure=poll, areas=[area], topic={"topic_id": 1, "query_id": "data-centers"})
    body = _get(monkeypatch, conn, "/api/topics/data-centers/survey-map").json()
    a = body["areas"][0]
    assert body["measure"]["kind"] == "opinion"
    assert (a["value_pct"], a["favor_pct"], a["unsure_pct"]) == (56.0, 29.0, 16.0)
    assert (a["field_start"], a["field_end"]) == ("2026-06-05", "2026-06-12")
    assert (a["pollster"], a["question_text"], a["favor_label"], a["poll_url"]) == (
        "Pollster", "Question?", "Support", "https://example.edu/poll",
    )


def test_other_surveys_have_no_poll_fields(monkeypatch) -> None:
    conn = _Conn(measure=_MEASURE, areas=[_area()])
    a = _get(monkeypatch, conn, "/api/topics/100144/survey-map").json()["areas"][0]
    assert a["pollster"] is None and a["question_text"] is None and a["favor_pct"] is None
