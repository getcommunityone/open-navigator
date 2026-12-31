"""Tests for push cache-version invalidation (#3551).

Covers:
- `POST /api/admin/cache-version` secret check (503 unset, 403 missing/wrong, 200 valid)
- Clearing response cache (memory + shared disk) and every inner cache named in #3551
- Multi-worker stamp-file propagation with zero DB calls
- Boot version from `API_DATA_VERSION` env or stamp file (no DB call)
- `served_data_version` is no longer wired onto `ResponseCacheMiddleware` in `api/main.py`
- `hosting.warm_api.push_cache_version` helper
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Self

import pytest
from core_lib.http.response_cache import ResponseCacheConfig, ResponseCacheMiddleware
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import data_version as dv
from api.routes import cache_admin


def _real_stamp_file() -> Path:
    cfg = ResponseCacheConfig.from_env("API", prefixes=("/api",))
    return dv.version_stamp_file(cfg.shared_dir)


@pytest.fixture(autouse=True)
def _hold_real_stamp_file(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """#4183: a push here reached every registered middleware, including `api.main`'s when another test file had
    started it, and wrote "v2" to the real `data_version.txt`. Each test gets its own registry, and the real stamp file
    must read the same after the test as before."""
    monkeypatch.setattr(cache_admin, "_middleware_refs", [])
    real = _real_stamp_file()
    before = real.read_bytes() if real.exists() else None
    yield
    after = real.read_bytes() if real.exists() else None
    assert after == before, f"a test changed the real stamp file {real}"


def _make_cached_app(
    tmp_path: Path,
    *,
    initial_version: str | None = "v1",
    stamp_file: Path | None = None,
) -> tuple[FastAPI, list[ResponseCacheMiddleware], dict[str, int]]:
    app = FastAPI()
    app.include_router(cache_admin.router, prefix="/api")
    calls = {"n": 0}

    @app.get("/api/topics/probe")
    async def probe() -> dict[str, int]:
        calls["n"] += 1
        return {"n": calls["n"]}

    captured: list[ResponseCacheMiddleware] = []

    def _on_init(mw: ResponseCacheMiddleware) -> None:
        captured.append(mw)
        cache_admin.register_response_cache_middleware(mw)

    cfg = ResponseCacheConfig(
        enabled=True,
        prefixes=("/api/topics",),
        ttl_s=60.0,
        versioned_ttl_s=3600.0,
        shared_dir=str(tmp_path / "shared"),
        shared_max_mb=16.0,
    )
    app.add_middleware(
        ResponseCacheMiddleware,
        config=cfg,
        initial_version=initial_version,
        stamp_file=stamp_file,
        on_init=_on_init,
    )
    return app, captured, calls


def test_secret_check_503_when_unset_and_403_when_wrong(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app, _, _ = _make_cached_app(tmp_path)
    client = TestClient(app)

    monkeypatch.delenv("API_CACHE_ADMIN_SECRET", raising=False)
    r = client.post("/api/admin/cache-version", json={"version": "v2"})
    assert r.status_code == 503

    monkeypatch.setenv("API_CACHE_ADMIN_SECRET", "top-secret-token")
    assert (
        client.post("/api/admin/cache-version", json={"version": "v2"}).status_code
        == 403
    )
    assert (
        client.post(
            "/api/admin/cache-version",
            headers={"X-Cache-Admin": "wrong"},
            json={"version": "v2"},
        ).status_code
        == 403
    )
    with pytest.raises(cache_admin.HTTPException) as exc_info:
        asyncio.run(
            cache_admin.set_cache_version(
                cache_admin.CacheVersionRequest(version="v2"),
                x_cache_admin="café",
            )
        )
    assert exc_info.value.status_code == 403
    assert (
        client.post(
            "/api/admin/cache-version",
            headers={"X-Cache-Admin": "top-secret-token"},
            json={"version": "   "},
        ).status_code
        == 422
    )


def test_push_clears_response_cache_and_inner_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("API_CACHE_ADMIN_SECRET", "s3cr3t")
    stamp = tmp_path / "data_version.txt"
    app, captured, calls = _make_cached_app(
        tmp_path, initial_version="v1", stamp_file=stamp
    )
    client = TestClient(app)

    # Populate response cache (memory + shared disk).
    r1 = client.get("/api/topics/probe")
    r2 = client.get("/api/topics/probe")
    assert r1.headers["x-cache"] == "MISS"
    assert r2.headers["x-cache"] == "HIT"
    assert r1.json() == {"n": 1}

    # Populate inner caches across the modules named in #3551.
    from api import privacy_redaction, seo, seo_detail, topic_readings
    from api.routes import (
        alpr_camera_points,
        bills_neon,
        health_center_points,
        stats,
        stats_neon,
        topics,
        trending,
    )

    privacy_redaction._cache["by_place"] = {("AL", "Tuscaloosa"): {"Mayor"}}
    privacy_redaction._cache["by_state"] = {"AL": {"Gov"}}
    privacy_redaction._cache["ok"] = True
    seo._stories_cache["value"] = [{"slug": "s"}]
    seo_detail._sitemap_cache["k"] = (1.0, [])
    seo_detail._detail_cache["k"] = (1.0, None)  # type: ignore[assignment]
    topics._places_cache[(1, "a", "b", None)] = (1.0, None)  # type: ignore[assignment]
    topic_readings._contest_cache[("k",)] = (1.0, None)
    trending._trending_cache["k"] = (1.0, {})
    alpr_camera_points._cache[("k",)] = (1.0, None)  # type: ignore[assignment]
    health_center_points._cache[("k",)] = (1.0, None)  # type: ignore[assignment]
    bills_neon._map_cache["k"] = {}
    bills_neon._map_cache_time = 123
    stats_neon.STATS_CACHE["national"] = {"stats": {}}
    stats_neon._REFERENCE_COUNTS_CACHE["national"] = {"counts": {}}
    stats.STATS_CACHE["national"] = {"stats": {}}

    resp = client.post(
        "/api/admin/cache-version",
        headers={"X-Cache-Admin": "s3cr3t"},
        json={"version": "v2"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["version"] == "v2"
    # 1 memory + 1 shared + 14 inner entries = 16
    assert body["dropped"] >= 16
    assert captured[0].current_version == "v2"
    assert stamp.read_text(encoding="utf-8").strip() == "v2"

    # Every inner cache is empty now. The officials are not kept while a new list loads (#5947).
    assert privacy_redaction._cache["at"] == 0.0
    assert privacy_redaction._cache["ok"] is False
    assert privacy_redaction._cache["by_place"] == {}
    assert privacy_redaction._cache["by_state"] == {}
    assert seo._stories_cache["value"] is None
    assert seo_detail._sitemap_cache == {}
    assert seo_detail._detail_cache == {}
    assert topics._places_cache == {}
    assert topic_readings._contest_cache == {}
    assert trending._trending_cache == {}
    assert alpr_camera_points._cache == {}
    assert health_center_points._cache == {}
    assert bills_neon._map_cache == {}
    assert bills_neon._map_cache_time is None
    assert stats_neon.STATS_CACHE == {}
    assert stats_neon._REFERENCE_COUNTS_CACHE == {}
    assert stats.STATS_CACHE == {}

    # Next request is a MISS and reads fresh data.
    r3 = client.get("/api/topics/probe")
    assert r3.headers["x-cache"] == "MISS"
    assert r3.json() == {"n": 2}
    assert calls["n"] == 2


def test_sibling_worker_sees_pushed_version_via_stamp_file_without_db(
    tmp_path: Path,
) -> None:
    stamp = tmp_path / "data_version.txt"
    calls = {"n": 0}

    async def backend(scope: Any, receive: Any, send: Any) -> None:
        calls["n"] += 1
        body = json.dumps({"n": calls["n"]}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": body})

    cfg = ResponseCacheConfig(
        enabled=True,
        prefixes=("/api/topics",),
        ttl_s=60.0,
        versioned_ttl_s=3600.0,
        shared_dir=str(tmp_path / "shared"),
    )
    worker2_inner_clears = {"n": 0}
    worker1 = ResponseCacheMiddleware(
        backend, cfg, initial_version="v1", stamp_file=stamp
    )
    worker2 = ResponseCacheMiddleware(
        backend,
        cfg,
        initial_version="v1",
        stamp_file=stamp,
        on_version_change=lambda: worker2_inner_clears.__setitem__(
            "n", worker2_inner_clears["n"] + 1
        ),
    )

    async def _req(
        mw: ResponseCacheMiddleware, path: str = "/api/topics/probe"
    ) -> tuple[bytes | None, dict[str, int]]:
        headers: dict[bytes, bytes] = {}
        chunks: list[bytes] = []

        async def send(msg: dict[str, Any]) -> None:
            if msg["type"] == "http.response.start":
                headers.update((k.lower(), v) for k, v in msg["headers"])
            elif msg["type"] == "http.response.body":
                chunks.append(msg.get("body", b""))

        scope = {
            "type": "http",
            "method": "GET",
            "path": path,
            "query_string": b"",
            "headers": [],
        }
        await mw(scope, lambda: None, send)  # type: ignore[arg-type]
        return headers.get(b"x-cache"), json.loads(b"".join(chunks))

    async def _run() -> None:
        assert await _req(worker1) == (b"MISS", {"n": 1})
        assert await _req(worker2) == (b"SHARED", {"n": 1})
        assert await _req(worker2) == (b"HIT", {"n": 1})
        assert worker2_inner_clears["n"] == 0

        # Worker 1 receives push; writes stamp file + clears shared cache.
        worker1.set_version("v2")

        # Worker 2 sees the stamp file change on its very next request — no DB call — and clears inner caches.
        assert await _req(worker2) == (b"MISS", {"n": 2})
        assert worker2.current_version == "v2"
        assert worker2_inner_clears["n"] == 1

        # A non-cached route (e.g. /sitemap.xml) on Worker 2 also detects a subsequent version push.
        worker1.set_version("v3")
        assert await _req(worker2, path="/sitemap.xml") == (None, {"n": 3})
        assert worker2.current_version == "v3"
        assert worker2_inner_clears["n"] == 2

    asyncio.run(_run())


def test_boot_data_version_prefers_env_then_stamp_file_without_db(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stamp = tmp_path / "data_version.txt"
    monkeypatch.delenv("API_DATA_VERSION", raising=False)
    assert dv.boot_data_version(stamp) is None

    stamp.write_text("stamp-2026-12-15\n", encoding="utf-8")
    assert dv.boot_data_version(stamp) == "stamp-2026-12-15"

    monkeypatch.setenv("API_DATA_VERSION", "env-2026-12-15")
    assert dv.boot_data_version(stamp) == "env-2026-12-15"


def test_served_data_version_not_wired_to_response_cache_middleware() -> None:
    import api.main as m

    rc_mw = [mw for mw in m.app.user_middleware if mw.cls is ResponseCacheMiddleware]
    assert len(rc_mw) == 1
    assert "version" not in rc_mw[0].kwargs
    assert "initial_version" in rc_mw[0].kwargs


def test_warm_api_push_cache_version(monkeypatch: pytest.MonkeyPatch) -> None:
    from hosting import warm_api

    # Without secret, returns None without making any network call.
    monkeypatch.delenv("API_CACHE_ADMIN_SECRET", raising=False)
    assert warm_api.push_cache_version("http://example.invalid", "v9") is None

    # With secret, posts JSON + header.
    seen: dict[str, Any] = {}

    class _FakeResp:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b'{"dropped": 5, "version": "v9"}'

    def _fake_urlopen(req: Any, timeout: float = 15.0) -> _FakeResp:
        seen["url"] = req.full_url
        seen["method"] = req.get_method()
        seen["header"] = req.get_header("X-cache-admin")
        seen["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResp()

    monkeypatch.setattr(warm_api.urllib.request, "urlopen", _fake_urlopen)
    out = warm_api.push_cache_version("http://localhost:8001", "v9", secret="abc")
    assert out == {"dropped": 5, "version": "v9"}
    assert seen == {
        "url": "http://localhost:8001/api/admin/cache-version",
        "method": "POST",
        "header": "abc",
        "body": {"version": "v9"},
    }


@pytest.mark.parametrize("new_list_loads", [True, False])
def test_a_name_taken_off_the_officials_list_is_never_served_or_stored_in_full_after_a_push_5947(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, new_list_loads: bool
) -> None:
    """The first answer after a publish waits for the new list; when that can't load, every name is shortened. The old list
    is used for neither, so the stored copy is right too. The people here are made up."""
    from api import privacy_redaction as pr

    monkeypatch.setenv("API_CACHE_ADMIN_SECRET", "s3cr3t")
    listed = [["Pat Example", "Sam Sample"]]

    async def read() -> tuple[list[dict[str, str]], list[Any]]:
        await asyncio.sleep(0.05)
        if listed[0] is None:
            raise RuntimeError("the database is away")
        return [{"state_code": "AL", "jurisdiction": "Exampleton", "full_name": n, "office": "government"} for n in listed[0]], []

    monkeypatch.setattr(pr, "_cache", {"at": 0.0, "ok": False, "by_place": {}, "by_state": {}, "loaded_at": 0.0})
    monkeypatch.setattr(pr, "_lock", asyncio.Lock())
    monkeypatch.setattr(pr, "_refreshing", None)
    monkeypatch.setattr(pr, "_read_officials", read)

    app = FastAPI()
    app.include_router(cache_admin.router, prefix="/api")

    @app.get("/api/topics/said")
    async def said() -> Any:
        row = {"state_code": "AL", "jurisdiction_name": "Exampleton", "excerpt": "My name is Pat Example. I agree with Sam Sample."}
        return await pr.redact_response({"items": [row]})

    app.add_middleware(
        ResponseCacheMiddleware,
        config=ResponseCacheConfig(prefixes=("/api/topics",), shared_dir=str(tmp_path / "shared")),
        initial_version="v1",
        on_init=cache_admin.register_response_cache_middleware,
    )
    with TestClient(app) as client:

        def ask() -> tuple[str, str]:
            r = client.get("/api/topics/said")
            return r.headers["x-cache"], r.json()["items"][0]["excerpt"]

        assert "Pat Example" in ask()[1]  # an official, shown in full
        listed[0] = ["Sam Sample"] if new_list_loads else None
        pushed = client.post("/api/admin/cache-version", headers={"X-Cache-Admin": "s3cr3t"}, json={"version": "v2"})
        assert pushed.status_code == 200
        for state in ("MISS", "HIT"):
            got, text = ask()
            assert got == state and "Pat Example" not in text and "Pat E." in text
            assert ("Sam Sample" in text) == new_list_loads
