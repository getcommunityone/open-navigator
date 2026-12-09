"""#2766: website-lookup admin routes. The store is faked; no database, no network."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager

import httpx
from ingestion.website_lookup import store
from ingestion.website_lookup.batches import Place

import api.routes.website_lookup as wl
from api.auth import require_admin
from api.main import app


def _call(method, path, **kw):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


@contextmanager
def _fake_conn(dsn=None):
    yield object()


def _fake_store(monkeypatch, stored):
    monkeypatch.setattr(wl, "DATABASE_URL", "postgresql://fake")
    monkeypatch.setattr(store, "connect", _fake_conn)
    monkeypatch.setattr(store, "ensure_tables", lambda c: None)
    monkeypatch.setattr(store, "batch_counts", lambda c: {"total": 3, "done": 1, "skipped": 1, "todo": 1})
    monkeypatch.setattr(store, "status_counts", lambda c, n=None: {"verified": 2, "rejected:shared_host": 1})
    monkeypatch.setattr(store, "next_todo", lambda c, after=0: 3)
    batch = (2, ["a_1", "b_2"], "https://www.google.com/search?udm=50&q=x", "done", None)
    monkeypatch.setattr(store, "get_batch", lambda c, n: batch if n == 2 else None)
    monkeypatch.setattr(
        store,
        "batch_places",
        lambda c, ids: [Place("a_1", "Alpha", "city", "AL"), Place("b_2", "Beta", "town", "VT")],
    )
    monkeypatch.setattr(store, "covered_ids", lambda c, ids: {"b_2"})
    monkeypatch.setattr(store, "repack", lambda c: stored.append(("repack",)) or 0)
    monkeypatch.setattr(
        store,
        "batch_answers",
        lambda c, n: [("a_1", "Alpha", "AL", "https://a.gov", "pending", None, None, 7, "official", "claude says", "claude", None)],
    )
    monkeypatch.setattr(store, "submit", lambda c, n, text: stored.append((n, text)) or 1)
    monkeypatch.setattr(store, "owner_review", lambda c, i, v: stored.append(("review", i, v)) or i == 7)
    monkeypatch.setattr(store, "set_status", lambda c, n, s: stored.append((n, s)))
    monkeypatch.setattr(wl.checking, "run_checks_guarded", lambda *a, **k: stored.append(("check", a[:2])))


def test_routes_are_admin_only():
    assert _call("GET", "/api/admin/website-lookup/summary").status_code in (401, 403)
    assert _call("POST", "/api/admin/website-lookup/batches/1/skip").status_code in (401, 403)
    assert _call("POST", "/api/admin/website-lookup/answers/1/review", json={"verdict": "official"}).status_code in (401, 403)


def test_summary_batch_submit_skip_recheck(monkeypatch):
    stored: list = []
    _fake_store(monkeypatch, stored)
    app.dependency_overrides[require_admin] = lambda: type("U", (), {"email": "a@b"})()
    try:
        s = _call("GET", "/api/admin/website-lookup/summary").json()
        assert (s["done"], s["skipped"], s["todo"], s["next_batch_no"]) == (1, 1, 1, 3)
        assert s["verified"] == 2 and s["rejected"] == 1

        b = _call("GET", "/api/admin/website-lookup/batches/2").json()
        assert b["batch_no"] == 2 and b["checking"] is True
        # #2794: b_2 already has a website, so it is left out of the prompt and the Google link.
        assert b["covered_ids"] == ["b_2"] and b["place_lines"] == ["a_1,Alpha, AL"]
        assert "a_1" in b["google_url"] and "b_2" not in b["google_url"]
        assert b["answers"][0]["check_status"] == "pending"
        assert b["answers"][0]["review_verdict"] == "official" and b["answers"][0]["reviewed_by"] == "claude"
        assert _call("GET", "/api/admin/website-lookup/batches/9").status_code == 404

        r = _call("POST", "/api/admin/website-lookup/batches/2/submit", json={"text": "a_1,a.gov"})
        assert r.status_code == 200 and r.json()["answers_stored"] == 1
        assert (2, "a_1,a.gov") in stored and ("check", (2, ("pending",))) in stored

        assert _call("POST", "/api/admin/website-lookup/batches/2/skip").json()["status"] == "skipped"
        assert _call("POST", "/api/admin/website-lookup/batches/2/recheck").status_code == 200
        assert ("check", (2, ("unreachable",))) in stored
        assert _call("POST", "/api/admin/website-lookup/batches/9/skip").status_code == 404

        r = _call("POST", "/api/admin/website-lookup/answers/7/review", json={"verdict": "not_official"})
        assert r.status_code == 200 and r.json()["reviewed_by"] == "owner"
        assert ("review", 7, "not_official") in stored
        assert _call("POST", "/api/admin/website-lookup/answers/8/review", json={"verdict": "official"}).status_code == 404
        assert _call("POST", "/api/admin/website-lookup/answers/7/review", json={"verdict": "unsure"}).status_code == 422
    finally:
        app.dependency_overrides.pop(require_admin, None)
