"""#3473: Facebook meetings admin routes. The store and the downloader are faked; no database, no network."""

from __future__ import annotations

import asyncio
import time
from contextlib import contextmanager

import httpx
from ingestion.manual_recording import facebook
from ingestion.manual_recording import store as rec
from ingestion.meeting_lookup import store as lookup_store

import api.routes.facebook_meetings as fm
from api.auth import require_admin
from api.main import app

VIDEO = "https://www.facebook.com/townofmoody/videos/1234567890/"


def _call(method, path, **kw):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


@contextmanager
def _fake_conn(dsn=None):
    yield object()


def _admin(monkeypatch):
    monkeypatch.setattr(lookup_store, "connect", _fake_conn)
    monkeypatch.setattr(rec, "ensure_table", lambda c: None)
    monkeypatch.setattr(fm, "_jobs", {})
    app.dependency_overrides[require_admin] = lambda: type("U", (), {"email": "a@b"})()


def _wait(job_id):
    for _ in range(100):
        body = _call("GET", f"/api/admin/facebook-meetings/download/{job_id}").json()
        if body["state"] != "running":
            return body
        time.sleep(0.02)
    raise AssertionError("download never finished")


def test_routes_are_admin_only():
    assert _call("GET", "/api/admin/facebook-meetings").status_code in (401, 403)
    assert _call(
        "POST", "/api/admin/facebook-meetings/download", json={}
    ).status_code in (401, 403)


def test_lists_unheld_meetings(monkeypatch):
    _admin(monkeypatch)
    seen = []
    row = {
        "meeting_lookup_id": 29,
        "place_text": "Moody, AL",
        "body_text": "Moody City Council",
        "meeting_date": "2026-10-12",
        "link": None,
        "jurisdiction_id": "moody_0151096",
        "place": "Moody",
        "proposition_slug": "license-plate-readers.p2-limits",
    }
    monkeypatch.setattr(rec, "unheld_meetings", lambda c, s: seen.append(s) or [row])
    try:
        r = _call("GET", "/api/admin/facebook-meetings?state_code=al")
        assert r.status_code == 200
        body = r.json()
        assert body["state_code"] == "AL" and body["count"] == 1
        assert body["meetings"][0]["jurisdiction_id"] == "moody_0151096"
        assert seen == ["al"]
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_download_saves_one_video(monkeypatch):
    _admin(monkeypatch)
    calls = []

    def fake_download(conn, url, jid, d, lookup_id):
        calls.append((url, jid, d.isoformat(), lookup_id))
        return {
            "recording_id": "facebook:1234567890",
            "file_path": "/x/al/1234567890.m4a",
            "duration_seconds": 3600.0,
            "place": "Moody",
            "meeting_date": d.isoformat(),
        }

    monkeypatch.setattr(facebook, "download", fake_download)
    try:
        r = _call(
            "POST",
            "/api/admin/facebook-meetings/download",
            json={
                "url": VIDEO,
                "jurisdiction_id": "moody_0151096",
                "meeting_date": "2026-10-12",
                "meeting_lookup_id": 29,
            },
        )
        assert r.status_code == 200 and r.json()["state"] == "running"
        done = _wait(r.json()["job_id"])
        assert done["state"] == "saved"
        assert done["recording_id"] == "facebook:1234567890"
        assert calls == [(VIDEO, "moody_0151096", "2026-10-12", 29)]
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_login_wall_stops_with_its_reason(monkeypatch):
    _admin(monkeypatch)

    def wall(*a, **k):
        raise facebook.StopFetch("Facebook asked to log in: stopping")

    monkeypatch.setattr(facebook, "download", wall)
    try:
        r = _call(
            "POST",
            "/api/admin/facebook-meetings/download",
            json={
                "url": VIDEO,
                "jurisdiction_id": "moody_0151096",
                "meeting_date": "2026-10-12",
            },
        )
        done = _wait(r.json()["job_id"])
        assert done["state"] == "stopped"
        assert "log in" in done["reason"]
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_page_or_post_link_is_refused_before_any_fetch(monkeypatch):
    _admin(monkeypatch)
    monkeypatch.setattr(
        facebook,
        "download",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("fetched")),
    )
    try:
        r = _call(
            "POST",
            "/api/admin/facebook-meetings/download",
            json={
                "url": "https://www.facebook.com/townofmoody/",
                "jurisdiction_id": "moody_0151096",
                "meeting_date": "2026-10-12",
            },
        )
        assert r.status_code == 422
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_second_download_waits_for_the_first(monkeypatch):
    _admin(monkeypatch)
    fm._jobs["busy"] = fm.DownloadJob(job_id="busy", state="running", url=VIDEO)
    try:
        r = _call(
            "POST",
            "/api/admin/facebook-meetings/download",
            json={
                "url": VIDEO,
                "jurisdiction_id": "moody_0151096",
                "meeting_date": "2026-10-12",
            },
        )
        assert r.status_code == 409
    finally:
        app.dependency_overrides.pop(require_admin, None)
