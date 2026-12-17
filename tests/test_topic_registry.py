"""Topic status registry (#1851) and the topics routes that serve it. Mocked pool; rows are test stand-ins."""
from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI

from api import topic_registry as reg
from api.routes import topics

ALL_THEMES = {
    -1, 0, 2, 3, 5, 7, 8, 9, 12, 14, 15, 16, 17, 18, 20, 21, 22, 23, 24, 25, 27, 28, 29, 30, 31, 33, 34, 35, 36, 37,
    39, 40, 43, 45, 46, 47, 48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 64, 65, 66, 68, 69, 70, 73, 74, 77, 78,
    79, 82, 83, 85, 89, 90, 91, 94, 95, 96, 97, 105, 106, 107, 109, 110, 121,
}


def test_all_75_themes_classified() -> None:
    assert len(ALL_THEMES) == 75
    assert set(reg.TOPIC_STATUS) == ALL_THEMES == set(reg.THEME_SLUGS)
    assert not [t for t, s in reg.TOPIC_STATUS.items() if s.status == "active"]  # themes are never inactive
    assert sum(s.status == "retired" for s in reg.TOPIC_STATUS.values()) == 28


def test_merged_into_slugs_exist_in_seed() -> None:
    for tid, st in reg.TOPIC_STATUS.items():
        if st.status == "merged":
            assert st.merged_into in reg.CURATED_SLUGS, (tid, st.merged_into)
        else:
            assert st.merged_into is None


def test_known_mappings() -> None:
    assert reg.topic_status(27) == reg.TopicStatus("merged", "homelessness-and-shelters")
    assert reg.topic_status(23).merged_into == "fire-and-ems" == reg.topic_status(22).merged_into
    assert reg.topic_status(121).merged_into == "budget"
    assert reg.topic_status(8).status == "retired" and reg.topic_status(85).status == "retired"
    assert reg.topic_status(100001).status == "active"  # data-centers: listed true in topic_activation.csv


def test_resolve_slug() -> None:
    assert reg.resolve_slug("gun-violence") == ("gun-violence", reg.TopicStatus("merged", "guns"))
    assert reg.resolve_slug("8")[1].status == "retired"
    assert reg.resolve_slug("data-centers") == ("data-centers", reg.TopicStatus("active"))


def test_a_topic_never_redirects_to_itself() -> None:
    # #4361: 27 curated topics share their slug with the old theme they replaced, and their pages were blank.
    shared = reg.CURATED_SLUGS & set(reg.THEME_SLUGS.values())
    assert "affordable-housing" in shared
    for slug in reg.CURATED_SLUGS:
        assert reg.resolve_slug(slug) == (slug, reg.TopicStatus("active"))  # then read from the curated topic's own row
    assert reg.resolve_slug("83") == ("affordable-housing", reg.TopicStatus("merged", "affordable-housing"))
    assert "ORDER BY t.topic_id DESC" in topics._DETAIL_SQL  # the curated row (id >= 100000), not the old theme's


def test_activation_listed_true_false_and_unlisted(tmp_path, monkeypatch) -> None:
    f = tmp_path / "act.csv"
    f.write_text("query_id,active,decided_on,note\ndata-centers,true,2026-12-06,x\nguns,false,2026-12-06,x\n")
    monkeypatch.setattr(reg, "ACTIVE_CURATED", reg.load_activation(f))
    assert reg.topic_status(100001).status == "active"  # listed true
    guns = next(i for i, s in reg.CURATED_IDS.items() if s == "guns")
    assert reg.topic_status(guns).status == "inactive"  # listed false
    pickle = next(i for i, s in reg.CURATED_IDS.items() if s == "pickleball")
    assert reg.topic_status(pickle).status == "inactive"  # not listed


def test_themes_unchanged_by_activation(monkeypatch) -> None:
    monkeypatch.setattr(reg, "ACTIVE_CURATED", frozenset())
    assert reg.topic_status(27).status == "merged" and reg.topic_status(8).status == "retired"


def test_missing_activation_file_keeps_every_curated_topic_active(tmp_path, monkeypatch) -> None:
    assert reg.load_activation(tmp_path / "nope.csv") is None
    monkeypatch.setattr(reg, "ACTIVE_CURATED", None)
    assert all(reg.topic_status(i).status == "active" for i in reg.CURATED_IDS)


def test_active_topics_are_the_owner_list() -> None:
    # Five for the first release (2026-12-06), plus access to health care (#2292) and jobs and workforce (#2312), 2026-12-07,
    # and entertainment (#3770), 2026-12-15.
    assert reg.ACTIVE_CURATED == {
        "data-centers", "license-plate-readers", "short-term-rentals", "homelessness-and-shelters", "traffic-safety",
        "access-to-health-care", "jobs-and-workforce", "entertainment",
    }
    assert {s for i, s in reg.CURATED_IDS.items() if reg.topic_status(i).status == "active"} == reg.ACTIVE_CURATED


class _Conn:
    def __init__(self, rows: list[dict[str, Any]], one: dict[str, Any] | None = None) -> None:
        self.rows, self.one = rows, one

    async def fetch(self, *_a: Any) -> list[dict[str, Any]]:
        return self.rows

    async def fetchrow(self, *_a: Any) -> dict[str, Any] | None:
        return self.one


class _Acq:
    def __init__(self, c: _Conn) -> None:
        self.c = c

    async def __aenter__(self) -> _Conn:
        return self.c

    async def __aexit__(self, *_: object) -> None:
        return None


class _Pool:
    def __init__(self, c: _Conn) -> None:
        self.c = c

    def acquire(self) -> _Acq:
        return _Acq(self.c)


def _get(monkeypatch, conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
    async def pool() -> _Pool:
        return _Pool(conn)

    monkeypatch.setattr(topics, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(topics.router)

    async def go() -> httpx.Response:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params or {})

    return asyncio.run(go())


def _row(tid: int, name: str, slug: str, source: str) -> dict[str, Any]:
    return {"topic_id": tid, "name": name, "query_id": slug, "keyword_stats": "[]", "transcript_occurrences": 1,
            "source": source, "meeting_count": None}


_ROWS = [_row(100001, "Data centers", "data-centers", "curated"), _row(65, "Gun violence", "gun-violence", "civicsearch"),
         _row(8, "Racial issues", "racial-issues", "civicsearch")]


def test_listing_omits_merged_and_retired(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(_ROWS), "/api/topics")
    assert r.status_code == 200
    body = r.json()
    assert [t["topic_id"] for t in body] == [100001]
    assert body[0]["status"] == "active" and body[0]["merged_into"] is None


def test_listing_include_inactive_carries_status(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(_ROWS), "/api/topics", {"include_inactive": "true"}).json()
    by = {t["topic_id"]: t for t in body}
    assert by[65]["status"] == "merged" and by[65]["merged_into"] == "guns"
    assert by[8]["status"] == "retired" and by[8]["merged_into"] is None


def test_merged_detail_returns_redirect_target(monkeypatch) -> None:
    for ref in ("65", "gun-violence"):
        r = _get(monkeypatch, _Conn([]), f"/api/topics/{ref}/status")
        assert r.status_code == 200
        assert r.json()["status"] == "merged" and r.json()["merged_into"] == "guns"


def test_retired_detail_has_no_counts(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn([]), "/api/topics/8/status")
    body = r.json()
    assert r.status_code == 200 and body["status"] == "retired" and body["merged_into"] is None
    assert not [k for k in body if "count" in k or "occurrence" in k]


def test_active_detail_and_unknown(monkeypatch) -> None:
    one = {"topic_id": 100001, "name": "Data centers", "query_id": "data-centers", "source": "curated"}
    r = _get(monkeypatch, _Conn([], one), "/api/topics/data-centers/status")
    assert r.json()["status"] == "active" and r.json()["name"] == "Data centers"
    assert _get(monkeypatch, _Conn([], None), "/api/topics/nope/status").status_code == 404


def test_listing_hides_inactive_curated_unless_asked(monkeypatch) -> None:
    rows = _ROWS + [_row(next(i for i, s in reg.CURATED_IDS.items() if s == "pickleball"), "Pickleball", "pickleball", "curated")]
    assert [t["query_id"] for t in _get(monkeypatch, _Conn(rows), "/api/topics").json()] == ["data-centers"]
    by = {t["query_id"]: t for t in _get(monkeypatch, _Conn(rows), "/api/topics", {"include_inactive": "true"}).json()}
    assert by["pickleball"]["status"] == "inactive"


def test_inactive_detail(monkeypatch) -> None:
    tid = next(i for i, s in reg.CURATED_IDS.items() if s == "pickleball")
    one = {"topic_id": tid, "name": "Pickleball", "query_id": "pickleball", "source": "curated"}
    assert _get(monkeypatch, _Conn([], one), "/api/topics/pickleball/status").json()["status"] == "inactive"
