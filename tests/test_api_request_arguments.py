"""Tests for GET /api/places/{jurisdiction_id}/request-arguments (#6019). Every request here is made up."""

from __future__ import annotations

import json
from datetime import date
from unittest.mock import AsyncMock, patch

import asyncpg
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import request_arguments

FIT = {"slug": "neighborhood_fit", "label": "Doesn't fit the neighborhood", "display_order": 1}
TRAFFIC = {"slug": "traffic_parking", "label": "Traffic or parking", "display_order": 2}


class _Conn:
    def __init__(self, rows=None, error=None):
        self.rows, self.error = rows or [], error

    async def fetch(self, _sql, *_params):
        if self.error:
            raise self.error
        return self.rows

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return self.conn


def _row(n: int, outcome: str, arguments=(), objection=True, **over):
    return {
        "event_decision_id": f"d{n}",
        "headline": f"Test rezoning {n} {outcome}",
        "meeting_date": date(2026, 1, n),
        "request_type": "rezoning",
        "outcome_code": outcome,
        "has_objection": objection,
        "state_code": "AL",
        "jurisdiction_name": "Testville",
        "arguments": json.dumps(list(arguments)),
        **over,
    }


def _get(rows=None, error=None):
    app = FastAPI()
    app.include_router(request_arguments.router, prefix="/api")
    with (
        patch("api.routes.request_arguments.get_db_pool", new=AsyncMock(return_value=_Pool(_Conn(rows, error)))),
        patch("api.routes.request_arguments.ensure_officials", new=AsyncMock()),
    ):
        return TestClient(app).get("/api/places/testville_0100001/request-arguments")


def _enough():
    denied = [_row(n, "denied", [FIT]) for n in range(1, 6)]
    objected = [_row(n, "approved", [TRAFFIC, FIT] if n == 6 else [TRAFFIC]) for n in range(6, 11)]
    quiet = [_row(n, "approved", objection=False, request_type="variance") for n in range(11, 14)]
    return sorted(denied + objected + quiet, key=lambda r: r["meeting_date"], reverse=True)


def test_counts_are_of_denials_and_of_approvals_with_an_objection():
    body = _get(_enough()).json()
    assert body["available"] is True
    assert (body["denied"], body["approved"], body["approved_with_objection"]) == (5, 8, 5)
    assert [(a["argument_slug"], a["denied"], a["approved"]) for a in body["arguments"]] == [
        ("neighborhood_fit", 5, 1),
        ("traffic_parking", 0, 5),
    ]
    assert (body["first_date"], body["last_date"]) == ("2026-01-01", "2026-01-13")
    assert body["request_types"] == [
        {"request_type": "rezoning", "approved": 5, "denied": 5},
        {"request_type": "variance", "approved": 3, "denied": 0},
    ]


def test_examples_are_the_newest_of_each_outcome_on_our_own_pages():
    fit = _get(_enough()).json()["arguments"][0]
    assert [(e["url"], e["outcome"]) for e in fit["examples"]] == [
        ("/decisions/d5", "denied"), ("/decisions/d4", "denied"), ("/decisions/d6", "approved"),
    ]


def test_too_few_decisions_show_nothing():
    body = _get([r for r in _enough() if r["event_decision_id"] != "d1"]).json()
    assert body["available"] is False
    assert body["arguments"] == [] and body["denied"] == 0


def test_an_applicants_name_in_a_headline_is_shortened():
    rows = _enough()
    next(r for r in rows if r["event_decision_id"] == "d5")["headline"] = "Applicant Susan Lane denied a rezoning"
    headline = _get(rows).json()["arguments"][0]["examples"][0]["headline"]
    assert "Susan Lane" not in headline


def test_before_the_tables_are_published_it_says_unavailable():
    assert _get(error=asyncpg.UndefinedTableError("land_use_request")).json()["available"] is False
    assert _get([]).json()["available"] is False
