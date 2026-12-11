"""#3199: the news-paste admin routes. The store is faked; no database, no network."""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from pathlib import Path

import httpx
from ingestion.news import paste_store
from ingestion.news.paste import Place

import api.routes.news_paste as np_routes
from api.auth import require_admin
from api.main import app

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "packages/ingestion/tests/fixtures/news/google_news_paste_data_centers_al_2026_12_11.txt"
)
BODY = {
    "topic_slug": "data-centers",
    "state_code": "AL",
    "query": "data centers alabama",
    "text": FIXTURE.read_text(),
}


def _call(method, path, **kw):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


class _Cur:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        pass

    def fetchall(self):
        return [(r,) for r in self.rows]


class _Conn:
    def __init__(self, held):
        self.held = held

    def cursor(self):
        return _Cur(self.held)


def _fake(monkeypatch, saved: list, held=()):
    @contextmanager
    def connect(dsn=None):
        yield _Conn(list(held))

    monkeypatch.setattr(np_routes, "DATABASE_URL", "postgresql://fake")
    monkeypatch.setattr(paste_store, "connect", connect)
    monkeypatch.setattr(paste_store, "ensure_tables", lambda c: None)
    monkeypatch.setattr(paste_store, "held_ids", lambda c, slug: set(held))
    monkeypatch.setattr(
        paste_store,
        "state_places",
        lambda c, s: [
            Place("lowndes_01085", "Lowndes County", "county"),
            Place("walker_01127", "Walker County", "county"),
        ],
    )

    def save_paste(conn, **kw):
        rows = list(kw["stories"])
        saved.append((kw, rows))
        return 42, len(rows), 0

    monkeypatch.setattr(paste_store, "save_paste", save_paste)


def _as_admin():
    app.dependency_overrides[require_admin] = lambda: type(
        "U", (), {"email": "a@b", "user_id": 7}
    )()


def test_routes_are_admin_only():
    app.dependency_overrides.pop(require_admin, None)
    assert _call("GET", "/api/admin/news-paste/topics").status_code in (401, 403)
    assert _call("POST", "/api/admin/news-paste/preview", json=BODY).status_code in (
        401,
        403,
    )
    assert _call(
        "POST", "/api/admin/news-paste/save", json={**BODY, "stories": []}
    ).status_code in (401, 403)


def test_topics_are_the_active_seven(monkeypatch):
    _as_admin()
    try:
        slugs = [
            t["slug"]
            for t in _call("GET", "/api/admin/news-paste/topics").json()["topics"]
        ]
    finally:
        app.dependency_overrides.pop(require_admin, None)
    assert "data-centers" in slugs and len(slugs) == 7


def test_preview_parses_matches_and_flags_duplicates(monkeypatch):
    saved: list = []
    held_id = np_routes.paste_story_id(
        "data-centers",
        "NBC News",
        "For decades, this Alabama county has reeled from a sewage crisis. Now, it’s battling a data center.",
    )
    _fake(monkeypatch, saved, held=[held_id])
    _as_admin()
    try:
        out = _call("POST", "/api/admin/news-paste/preview", json=BODY).json()
    finally:
        app.dependency_overrides.pop(require_admin, None)
    assert (
        out["search_url"]
        == "https://www.google.com/search?tbm=nws&q=data+centers+alabama"
    )
    assert len(out["stories"]) == 10 and "AI Mode" in out["skipped_lines"]
    by_pub = {s["publisher"]: s for s in out["stories"]}
    reflector = by_pub["Alabama Reflector"]
    assert (
        reflector["jurisdiction_id"],
        reflector["jurisdiction_name"],
        reflector["place_field"],
    ) == (
        "lowndes_01085",
        "Lowndes County",
        "title",
    )
    assert (
        reflector["story_at_precision"] == "about"
        and reflector["match_text"] == "data center"
    )
    assert reflector["url_kind"] == "search" and reflector["url"].startswith(
        "https://www.google.com/search?q=%22"
    )
    assert by_pub["NBC News"]["duplicate"] is True and reflector["duplicate"] is False
    assert (
        by_pub["Tuscaloosa Thread"]["story_at"] is None
        and by_pub["Tuscaloosa Thread"]["notes"]
    )
    assert by_pub["www.marketplace.org"]["jurisdiction_id"] is None
    assert saved == []  # preview saves nothing


def test_preview_rejects_unknown_topic_and_state(monkeypatch):
    _fake(monkeypatch, [])
    _as_admin()
    try:
        assert (
            _call(
                "POST",
                "/api/admin/news-paste/preview",
                json={**BODY, "topic_slug": "nope"},
            ).status_code
            == 400
        )
        assert (
            _call(
                "POST",
                "/api/admin/news-paste/preview",
                json={**BODY, "state_code": "PR"},
            ).status_code
            == 400
        )
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_save_keeps_only_selected_stories_found_in_the_paste(monkeypatch):
    saved: list = []
    _fake(monkeypatch, saved)
    _as_admin()
    stories = [
        {
            "publisher": "Alabama Reflector",
            "title": "Hearing in Lowndes County suit connected to data center delayed to January",
        },
        {
            "publisher": "wvtm",
            "title": "An Alabama county is preparing for a project that could reshape its future",
        },
        {"publisher": "Made Up", "title": "A headline that is not in the paste"},
    ]
    try:
        out = _call(
            "POST", "/api/admin/news-paste/save", json={**BODY, "stories": stories}
        ).json()
    finally:
        app.dependency_overrides.pop(require_admin, None)
    assert out == {"paste_id": 42, "saved": 2, "duplicates": 0, "not_in_paste": 1}
    kw, rows = saved[0]
    assert (
        kw["pasted_by"] == "7"
        and kw["topic_slug"] == "data-centers"
        and kw["state_code"] == "AL"
    )
    assert kw["raw_text"] == BODY["text"] and kw["query"] == "data centers alabama"
    assert [r.jurisdiction_id for r in rows] == ["lowndes_01085", "walker_01127"]
    assert all(r.url_kind == "search" for r in rows)


def test_save_tells_syndicated_headlines_apart_by_publisher(monkeypatch):
    saved: list = []
    _fake(monkeypatch, saved)
    _as_admin()
    text = "Pub A\nSame headline about data centers\n.\n2 days ago\n\nPub B\nSame headline about data centers\n.\n3 days ago\n"
    body = {
        **BODY,
        "text": text,
        "stories": [
            {"publisher": "Pub A", "title": "Same headline about data centers"}
        ],
    }
    try:
        out = _call("POST", "/api/admin/news-paste/save", json=body).json()
    finally:
        app.dependency_overrides.pop(require_admin, None)
    assert out["saved"] == 1
    assert [r.publisher for r in saved[0][1]] == ["Pub A"]
