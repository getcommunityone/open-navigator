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
    client = TestClient(app)
    a = client.get("/api/topics/__cache_probe_2383?x=1")
    b = client.get("/api/topics/__cache_probe_2383?x=1")
    assert a.status_code == b.status_code == 200
    assert a.json() == b.json() == {"n": 1}
    assert a.headers["x-cache"] == "MISS" and b.headers["x-cache"] == "HIT"
    assert "s-maxage" in a.headers["cache-control"]
    c = client.get(
        "/api/topics/__cache_probe_2383?x=1", headers={"Authorization": "Bearer t"}
    )
    assert c.json()["n"] == 2
