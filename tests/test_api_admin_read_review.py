"""#3106: admin read-review routes. The pool is faked; no database, no network."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import httpx

import api.routes.read_review as rr
from api.auth import User, require_admin
from api.main import app


def _call(method, path, **kw):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


def _item(blind: bool, kind: str = "side") -> dict:
    return {
        "item_id": "7",
        "video_id": "vid",
        "prompt_version": "pv1",
        "h": "ab",
        "start_seconds": 95,
        "video_url": "https://www.youtube.com/watch?v=vid",
        "jurisdiction_id": "J1",
        "state_code": "AL",
        "turn_id": "T5",
        "text": "I support it",
        "ai1": "for",
        "ai2": "public",
        "ai3": "yes",
        "extra": "Speaker: A. B.",
        "is_blind": blind,
    }


class FakeConn:
    def __init__(self, item, store, review_rows=None):
        self.item, self.store, self.review_rows = item, store, review_rows or {}

    async def execute(self, sql, *a):
        return None

    async def fetchrow(self, sql, *a):
        if "jname" in sql:
            return {"jname": "Tuscaloosa", "jstate": "AL", "mdate": "2024-07-12"}
        return self.item

    async def fetch(self, sql, *a):
        if "bronze_meeting_pass2_turn" in sql:
            return [
                {"speaker_label": "S2", "role": "official", "turn_text": "second"},
                {"speaker_label": "S1", "role": "public", "turn_text": "first"},
            ]
        if "GROUP BY item_id" in sql:
            return self.review_rows["items"]
        return self.review_rows["agg"]

    async def fetchval(self, sql, *a):
        return 102

    async def executemany(self, sql, rows):
        self.store.extend(rows)

    def transaction(self):
        @asynccontextmanager
        async def tx():
            yield

        return tx()


class FakePool:
    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _admin(monkeypatch, conn):
    async def pool():
        return FakePool(conn)

    monkeypatch.setattr(rr, "get_db_pool", pool)
    app.dependency_overrides[require_admin] = lambda: User(
        user_id=1, email="a@t.com", is_admin=True
    )


def teardown_function(_):
    app.dependency_overrides.pop(require_admin, None)


def test_routes_are_admin_only():
    assert _call("GET", "/api/admin/read-review/sets").status_code in (401, 403)
    assert _call("GET", "/api/admin/read-review/next?item_kind=side").status_code in (
        401,
        403,
    )
    assert _call(
        "GET", "/api/admin/read-review/progress?item_kind=side"
    ).status_code in (401, 403)
    body = {"fields": [{"field": "side", "verdict": "right"}]}
    assert _call("PUT", "/api/admin/read-review/side/7", json=body).status_code in (
        401,
        403,
    )


def test_next_hides_ai_value_for_blind(monkeypatch):
    _admin(monkeypatch, FakeConn(_item(True), []))
    j = _call("GET", "/api/admin/read-review/next?item_kind=side").json()
    assert j["is_blind"] is True
    assert [f["ai_value"] for f in j["fields"]] == [None, None, None]
    assert j["fields"][0]["choices"] == rr.SIDE_CHOICES
    assert j["video_url"].endswith("?v=vid&t=95s")
    assert j["context_before"] == ["S1 (public): first", "S2 (official): second"]
    assert j["jurisdiction_name"] == "Tuscaloosa"


def test_next_shows_ai_value_when_not_blind(monkeypatch):
    _admin(monkeypatch, FakeConn(_item(False), []))
    j = _call("GET", "/api/admin/read-review/next?item_kind=side").json()
    assert {f["field"]: f["ai_value"] for f in j["fields"]} == {
        "side": "for",
        "speaker_group": "public",
        "quote_supports_side": "yes",
    }


def test_next_204_when_done(monkeypatch):
    _admin(monkeypatch, FakeConn(None, []))
    assert _call("GET", "/api/admin/read-review/next?item_kind=side").status_code == 204


def test_put_upserts_verdicts(monkeypatch):
    store: list = []
    _admin(monkeypatch, FakeConn(_item(False), store))
    body = {
        "seconds_on_item": 12.5,
        "fields": [
            {"field": "side", "verdict": "wrong", "owner_value": "against"},
            {"field": "speaker_group", "verdict": "right"},
            {"field": "quote_supports_side", "verdict": "unsure"},
        ],
    }
    assert _call("PUT", "/api/admin/read-review/side/7", json=body).status_code == 204
    by = {r[2]: r for r in store}
    assert by["side"][3:7] == ("for", "against", "wrong", False)
    assert by["speaker_group"][3:7] == ("public", "public", "right", False)
    assert by["quote_supports_side"][4:6] == (None, "unsure")
    assert by["side"][7] == 12.5 and by["side"][8] == "pv1"


def test_put_blind_compares_to_hidden_ai_value(monkeypatch):
    store: list = []
    _admin(monkeypatch, FakeConn(_item(True), store))
    body = {
        "fields": [
            {"field": "side", "verdict": "right", "owner_value": "for"},
            {"field": "speaker_group", "verdict": "right", "owner_value": "staff"},
        ]
    }
    assert _call("PUT", "/api/admin/read-review/side/7", json=body).status_code == 204
    by = {r[2]: r for r in store}
    assert (by["side"][5], by["side"][6]) == ("right", True)
    assert (by["speaker_group"][5], by["speaker_group"][6]) == ("wrong", True)


def test_put_rejects_unknown_field_and_missing_item(monkeypatch):
    _admin(monkeypatch, FakeConn(_item(False), []))
    bad = {"fields": [{"field": "nope", "verdict": "right"}]}
    assert _call("PUT", "/api/admin/read-review/side/7", json=bad).status_code == 400
    _admin(monkeypatch, FakeConn(None, []))
    ok = {"fields": [{"field": "side", "verdict": "right"}]}
    assert _call("PUT", "/api/admin/read-review/side/7", json=ok).status_code == 404


def test_progress_math(monkeypatch):
    rows = {
        "items": [
            {"item_id": "1", "seconds": 10},
            {"item_id": "2", "seconds": 20},
            {"item_id": "3", "seconds": 40},
        ],
        "agg": [
            {"field": "side", "was_blind": False, "right_n": 3, "wrong_n": 1},
            {"field": "side", "was_blind": True, "right_n": 1, "wrong_n": 1},
            {"field": "speaker_group", "was_blind": False, "right_n": 0, "wrong_n": 0},
        ],
    }
    _admin(monkeypatch, FakeConn(None, [], rows))
    j = _call("GET", "/api/admin/read-review/progress?item_kind=side").json()
    assert j == {
        "reviewed": 3,
        "total": 102,
        "median_seconds": 20.0,
        "agreement_by_field": {"side": 0.75},
        "blind_agreement_by_field": {"side": 0.5},
    }
