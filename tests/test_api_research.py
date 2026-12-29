"""GET /api/research (#4762): the research we use or cite. The pool is mocked; these rows are test fixtures, never served."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import research as rs


class _Conn:
    def __init__(self, works=None, authors=None, uses=None, missing=False, broken=False):
        self.rows = {rs._WORKS_SQL: works or [], rs._AUTHORS_SQL: authors or [], rs._USES_SQL: uses or []}
        self.missing = missing
        self.broken = broken

    async def fetch(self, sql: str, *params: Any):
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if self.broken:
            raise RuntimeError("down")
        return self.rows[sql]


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


def _get(monkeypatch, conn: _Conn) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(rs, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(rs.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/research")

    return asyncio.run(go())


_PAPER = {"research_work_id": "w1", "title": "A paper", "work_type": "paper", "year": 2023, "venue": "Venue",
          "doi": "10.0/x", "url": "https://doi.org/10.0/x", "license": None}
_GROUP = {"research_work_id": "g1", "title": "A group", "work_type": "research_group", "year": None, "venue": None,
          "doi": None, "url": "https://example.org/", "license": None}
_AUTHORS = [
    {"research_work_id": "w1", "research_author_id": "a1", "display_name": "Ann Lee", "orcid": None, "author_role": "author"},
    {"research_work_id": "w1", "research_author_id": "a2", "display_name": "Bo Wu", "orcid": None, "author_role": "author"},
    {"research_work_id": "g1", "research_author_id": "a3", "display_name": "Cy Day", "orcid": None, "author_role": "founder"},
]
_USES = [
    {"research_work_id": "w1", "use_kind": "data", "how_we_use": "We load it.", "used_on_path": "/stories"},
    {"research_work_id": "g1", "use_kind": "method", "how_we_use": "We follow it.", "used_on_path": None},
]


def test_works_with_authors_uses_and_string_year(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(works=[_PAPER, _GROUP], authors=_AUTHORS, uses=_USES))
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    paper, group = body["works"]
    assert paper["year"] == "2023" and group["year"] is None
    assert [a["display_name"] for a in paper["authors"]] == ["Ann Lee", "Bo Wu"]
    assert paper["uses"] == [{"use_kind": "data", "how_we_use": "We load it.", "used_on_path": "/stories"}]
    assert group["authors"][0]["author_role"] == "founder" and group["uses"][0]["used_on_path"] is None


def test_bibtex_is_built_from_the_served_fields(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(works=[_PAPER, _GROUP], authors=_AUTHORS, uses=_USES)).json()
    paper, group = body["works"]
    assert paper["bibtex"].startswith("@misc{w1,")
    for line in ("title = {A paper}", "author = {Ann Lee and Bo Wu}", "year = {2023}", "howpublished = {Venue}",
                 "doi = {10.0/x}", "url = {https://doi.org/10.0/x}"):
        assert line in paper["bibtex"]
    # A research group is credited by its own name; its founders are not listed as authors.
    assert "author = {{A group}}" in group["bibtex"] and "Cy Day" not in group["bibtex"]


def test_bibtex_drops_braces_that_would_break_the_entry() -> None:
    entry = rs.bibtex_entry({**_PAPER, "title": "A {broken} title\\"}, [])
    assert "title = {A broken title}" in entry


def test_unpublished_tables_answer_unavailable_not_a_made_up_list(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json() == {"available": False, "works": []}


def test_a_database_failure_is_a_503(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(broken=True)).status_code == 503
