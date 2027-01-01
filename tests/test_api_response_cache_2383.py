"""#2383: the API serves repeat public answers from memory; signed-in and private routes always go through."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_cache_is_innermost_and_covers_only_public_routes() -> None:
    from core_lib.http.ratelimit import RateLimitMiddleware
    from core_lib.http.response_cache import ResponseCacheMiddleware

    import api.main as m

    order = [mw.cls for mw in m.app.user_middleware]
    # user_middleware lists outermost first: the cache must sit inside the rate limiter.
    assert order.index(ResponseCacheMiddleware) > order.index(RateLimitMiddleware)
    prefixes = m.response_cache_config.prefixes
    assert "/api/topics" in prefixes and "/api/data-centers" in prefixes
    for private in (
        "/api/auth",
        "/api/addresses",
        "/api/geocode",
        "/api/search",
        "/api/chat",
        "/api/contact",
        "/api/batch-jobs",
    ):
        assert not any(private.startswith(p) for p in prefixes), private


def test_a_public_route_answer_is_served_from_memory_the_second_time(
    monkeypatch,
) -> None:
    import api.main as m

    calls = {"n": 0}

    @m.app.get("/api/topics/__cache_probe_2383")
    async def probe():
        calls["n"] += 1
        return {"n": calls["n"]}

    # ``@app.get`` appends the route. When a built SPA is present (api/static/index.html,
    # e.g. after `npm run build` or in the Databricks image) main.py registers the greedy
    # ``/{full_path:path}`` catch-all last, and it answers every unmatched /api/* path
    # with 404, shadowing a route appended after it (#2883). Move the probe to the front
    # so it matches first whatever the build state; the middleware stack is unchanged.
    probe_route = m.app.router.routes.pop()
    assert probe_route.path == "/api/topics/__cache_probe_2383"
    m.app.router.routes.insert(0, probe_route)
    try:
        _check_probe(m.app)
    finally:
        m.app.router.routes.remove(probe_route)
        m.app.openapi_schema = None


def _check_probe(app) -> None:
    import uuid

    client = TestClient(app)
    url = f"/api/topics/__cache_probe_2383?x={uuid.uuid4().hex}"
    a = client.get(url)
    b = client.get(url)
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json() == {"n": 1}
    assert a.headers["x-cache"] == "MISS" and b.headers["x-cache"] == "HIT"
    assert "s-maxage" in a.headers["cache-control"]
    c = client.get(url, headers={"Authorization": "Bearer t"})
    assert c.json()["n"] == 2


def test_short_exact_uses_plain_ttl_and_bypass_query_params_skip_cache_5947(tmp_path) -> None:
    import asyncio
    import json
    from core_lib.http.response_cache import ResponseCacheConfig, ResponseCacheMiddleware

    calls = {"n": 0}

    async def backend(scope, receive, send):
        calls["n"] += 1
        body = json.dumps({"n": calls["n"]}).encode()
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": body})

    now = [100.0]
    cfg = ResponseCacheConfig(
        prefixes=("/api/reels",),
        short_exact=("/api/meetings",),
        bypass_query_params=("block", "block_group", "tract", "q"),
        ttl_s=60.0,
        versioned_ttl_s=3600.0,
        shared_dir=str(tmp_path / "shared"),
    )
    mw = ResponseCacheMiddleware(backend, cfg, clock=lambda: now[0], wall_clock=lambda: now[0], initial_version="v1")

    async def req(path: str, qs: bytes = b""):
        hdrs: dict[bytes, bytes] = {}
        chunks: list[bytes] = []

        async def send(msg):
            if msg["type"] == "http.response.start":
                hdrs.update((k.lower(), v) for k, v in msg["headers"])
            elif msg["type"] == "http.response.body":
                chunks.append(msg.get("body", b""))

        await mw({"type": "http", "method": "GET", "path": path, "query_string": qs, "headers": []}, lambda: None, send)
        return hdrs.get(b"x-cache"), hdrs.get(b"cache-control"), json.loads(b"".join(chunks))

    async def run():
        # short_exact uses ttl_s (60s), NOT versioned_ttl_s (3600s)
        x1, cc1, d1 = await req("/api/meetings", b"limit=12")
        assert x1 == b"MISS" and d1 == {"n": 1} and cc1 and b"stale-while-revalidate=300" in cc1
        assert (await req("/api/meetings", b"limit=12"))[0] == b"HIT"
        # long prefix stays cached past 60s
        assert (await req("/api/reels", b"limit=12"))[0] == b"MISS"
        now[0] += 61.0
        assert (await req("/api/meetings", b"limit=12"))[0] == b"MISS"
        assert (await req("/api/reels", b"limit=12"))[0] == b"HIT"
        # bypass query params never enter memory or shared cache
        before = calls["n"]
        for qs in (b"block_group=011250119014", b"q=zoning"):
            x, _, _ = await req("/api/reels", qs)
            assert x is None
            x2, _, _ = await req("/api/reels", qs)
            assert x2 is None
        assert calls["n"] == before + 4

    asyncio.run(run())
