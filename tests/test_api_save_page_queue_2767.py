"""#2767: the "Save a page" queue routes. The queue module and its store are faked; no database, no network."""

from __future__ import annotations

import asyncio
import types
from dataclasses import dataclass, replace

import httpx

import api.routes.save_page_queue as sp
from api.auth import require_admin
from api.main import app


def _call(method, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


@dataclass(frozen=True)
class Task:
    url: str
    state_code: str
    kind: str
    reason: str
    status: str = "todo"
    task_id: int | None = None
    saved_path: str | None = None
    links_found: int | None = None
    submitted_at: object = None
    correct_url: str | None = None
    other_url: str | None = None


class TaskStateError(ValueError):
    pass


class BotCheckPage(ValueError):
    pass


def _fake_queue(tasks: dict[int, Task], saved: list):
    def submit(t, html):
        if t.status == "done":
            raise TaskStateError("already saved")
        if not html.strip():
            raise ValueError("the pasted page is empty")
        if "One moment, please" in html:
            raise BotCheckPage("this is the bot-check page, not the directory")
        return replace(t, status="done", saved_path=f"data/cache/state_directories/{t.state_code}/x.html", links_found=3)

    def skip(t):
        if t.status != "todo":
            raise TaskStateError("only a task to do can be skipped")
        return replace(t, status="skipped")

    def reopen(t):
        if t.status != "skipped":
            raise TaskStateError("only a skipped task can go back")
        return replace(t, status="todo")

    def set_address(t, url):
        if t.kind != "government_site":
            raise TaskStateError("only a government's website can be given another address")
        if "." not in url:
            raise ValueError("that isn't a website address")
        return replace(t, status="done", correct_url=url)

    class Store:
        def __init__(self, conn):
            self.conn = types.SimpleNamespace(rollback=lambda: None)

        def ensure(self):
            pass

        def add_government_sites(self):
            raise RuntimeError("the survey table is missing")

        def get(self, i):
            return tasks.get(i)

        def next_todo(self, after=0):
            todo = sorted(i for i, t in tasks.items() if t.status == "todo")
            later = [i for i in todo if i > after]
            pick = (later or todo or [None])[0]
            return tasks.get(pick) if pick else None

        def previous(self, before):
            earlier = sorted(i for i in tasks if i < before)
            return tasks[earlier[-1]] if earlier else None

        def save(self, t):
            tasks[t.task_id] = t
            saved.append(t)

        def progress(self):
            out = {s: sum(1 for t in tasks.values() if t.status == s) for s in ("todo", "done", "skipped")}
            out["total"] = len(tasks)
            return out

    return types.SimpleNamespace(TaskStore=Store, submit=submit, set_address=set_address, skip=skip, reopen=reopen, TaskStateError=TaskStateError)


def _setup(monkeypatch):
    tasks = {
        1: Task("https://boroughs.org/dir", "PA", "state_directory", "error: bot check", task_id=1),
        2: Task("https://lkm.org/members", "KS", "league", "error: 403", task_id=2),
    }
    saved: list = []
    monkeypatch.setattr(sp, "DATABASE_URL", "postgresql://fake")
    monkeypatch.setattr(sp, "_queue", lambda: _fake_queue(tasks, saved))
    import psycopg2

    monkeypatch.setattr(psycopg2, "connect", lambda dsn: types.SimpleNamespace(close=lambda: None))
    monkeypatch.setitem(app.dependency_overrides, require_admin, lambda: None)
    return tasks, saved


def test_routes_are_admin_only():
    app.dependency_overrides.pop(require_admin, None)
    assert _call("GET", "/api/admin/website-lookup/save-page/next").status_code in (401, 403)
    assert _call("POST", "/api/admin/website-lookup/save-page/tasks/1/skip").status_code in (401, 403)


def test_next_shows_the_task_what_to_look_for_and_progress(monkeypatch):
    _setup(monkeypatch)
    try:
        r = _call("GET", "/api/admin/website-lookup/save-page/next")
        assert r.status_code == 200
        body = r.json()
        assert body["task"]["task_id"] == 1 and body["task"]["url"] == "https://boroughs.org/dir"
        assert "member places" in body["task"]["look_for"]
        assert body["progress"] == {"done": 0, "skipped": 0, "todo": 2, "total": 2}
        nxt = _call("GET", "/api/admin/website-lookup/save-page/next", params={"after": 1}).json()
        assert nxt["task"]["task_id"] == 2 and "league" in nxt["task"]["look_for"]
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_submit_files_the_page_and_reports_links(monkeypatch):
    _tasks, saved = _setup(monkeypatch)
    try:
        r = _call("POST", "/api/admin/website-lookup/save-page/tasks/1/submit", json={"html": "<a href='/x'>x</a>"})
        assert r.status_code == 200
        t = r.json()["task"]
        assert t["status"] == "done" and t["links_found"] == 3 and t["saved_path"].endswith("x.html")
        assert r.json()["progress"]["done"] == 1
        assert saved[-1].task_id == 1
        again = _call("POST", "/api/admin/website-lookup/save-page/tasks/1/submit", json={"html": "<p>x</p>"})
        assert again.status_code == 409
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_a_bot_check_or_empty_paste_is_refused_and_nothing_is_saved(monkeypatch):
    tasks, saved = _setup(monkeypatch)
    try:
        r = _call("POST", "/api/admin/website-lookup/save-page/tasks/1/submit", json={"html": "One moment, please..."})
        assert r.status_code == 422 and "bot-check" in r.text
        assert _call("POST", "/api/admin/website-lookup/save-page/tasks/1/submit", json={"html": "  "}).status_code == 422
        assert saved == [] and tasks[1].status == "todo"
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_skip_reopen_previous_and_404(monkeypatch):
    _tasks, _ = _setup(monkeypatch)
    try:
        assert _call("POST", "/api/admin/website-lookup/save-page/tasks/2/skip").json()["task"]["status"] == "skipped"
        assert _call("POST", "/api/admin/website-lookup/save-page/tasks/2/skip").status_code == 409
        assert _call("POST", "/api/admin/website-lookup/save-page/tasks/2/reopen").json()["task"]["status"] == "todo"
        prev = _call("GET", "/api/admin/website-lookup/save-page/tasks/2/previous").json()
        assert prev["task"]["task_id"] == 1
        assert _call("GET", "/api/admin/website-lookup/save-page/tasks/1/previous").json()["task"] is None
        assert _call("GET", "/api/admin/website-lookup/save-page/tasks/9").status_code == 404
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_no_database_is_503(monkeypatch):
    _setup(monkeypatch)
    monkeypatch.setattr(sp, "DATABASE_URL", None)
    try:
        assert _call("GET", "/api/admin/website-lookup/save-page/next").status_code == 503
    finally:
        app.dependency_overrides.pop(require_admin, None)


class _Cursor:
    def __init__(self, rows, fail=False):
        self.rows, self.fail, self.params = rows, fail, None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params):
        if self.fail:
            raise RuntimeError("no jurisdictions table")
        self.params = params

    def fetchall(self):
        return self.rows


def _with_places(monkeypatch, rows, fail=False):
    _setup(monkeypatch)
    q = sp._queue()
    cur = _Cursor(rows, fail)
    conn = types.SimpleNamespace(cursor=lambda: cur, rollback=lambda: None)
    base = q.TaskStore

    class Store(base):
        def __init__(self, c):
            super().__init__(c)
            self.conn = conn

    q.TaskStore = Store
    monkeypatch.setattr(sp, "_queue", lambda: q)
    return cur


PAGE = (
    "<a href='https://testville.example/'>City of Testville</a>"
    "<a href='https://www.facebook.com/testville'>Testville</a>"
    "<a href='https://twin.example/'>Twin</a>"
    "<a href='https://boroughs.org/about'>About us</a>"
)
# Test-only places: two places named Twin (a city and a town) make "Twin" pick the city, as the dbt match does.
PLACES = [
    ("testville_zz", "Testville", "city"),
    ("twin_city_zz", "Twin", "city"),
    ("twin_town_zz", "Twin", "town"),
    ("other_zz", "Otherplace", "county"),
]


def test_submit_lists_the_places_the_links_name(monkeypatch):
    cur = _with_places(monkeypatch, PLACES)
    try:
        r = _call("POST", "/api/admin/website-lookup/save-page/tasks/1/submit", json={"html": PAGE})
        assert r.status_code == 200
        assert r.json()["matched_places"] == [
            {"jurisdiction_id": "testville_zz", "name": "Testville", "link_url": "https://testville.example/"},
            {"jurisdiction_id": "twin_city_zz", "name": "Twin", "link_url": "https://twin.example/"},
        ]
        assert cur.params == ("PA",)
        # A later look at the task carries no places: they belong to the answer to the save.
        assert _call("GET", "/api/admin/website-lookup/save-page/tasks/1").json()["matched_places"] is None
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_a_failed_place_match_keeps_the_save(monkeypatch):
    _with_places(monkeypatch, [], fail=True)
    try:
        r = _call("POST", "/api/admin/website-lookup/save-page/tasks/1/submit", json={"html": PAGE})
        assert r.status_code == 200
        assert r.json()["task"]["status"] == "done" and r.json()["matched_places"] is None
    finally:
        app.dependency_overrides.pop(require_admin, None)


def test_a_government_gets_its_right_address_5754(monkeypatch):
    tasks, saved = _setup(monkeypatch)
    tasks[9] = Task("http://old.example/", "GA", "government_site", "x", task_id=9, other_url="https://new.example/")
    base = "/api/admin/website-lookup/save-page/tasks"
    assert _call("GET", f"{base}/9").json()["task"]["other_url"] == "https://new.example/"
    assert _call("POST", f"{base}/9/address", json={"url": "hello"}).status_code == 422
    assert saved == []
    done = _call("POST", f"{base}/9/address", json={"url": "https://new.example/"}).json()["task"]
    assert (done["status"], done["correct_url"]) == ("done", "https://new.example/")
    assert _call("POST", f"{base}/1/address", json={"url": "https://new.example/"}).status_code == 409
    assert _call("POST", f"{base}/404/address", json={"url": "https://new.example/"}).status_code == 404
