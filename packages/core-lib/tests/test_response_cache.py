"""#2383: the in-memory cache of public JSON answers."""

import asyncio
import json

from core_lib.http.response_cache import (
    ResponseCache,
    ResponseCacheConfig,
    ResponseCacheMiddleware,
    _Entry,
    cache_key,
)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class App:
    """A tiny ASGI app that counts calls and answers what it is told to."""

    def __init__(
        self, status=200, ctype=b"application/json", extra=(), body=None, delay=0.0
    ):
        self.calls = 0
        self.status, self.ctype, self.extra, self.body, self.delay = (
            status,
            ctype,
            list(extra),
            body,
            delay,
        )

    async def __call__(self, scope, receive, send):
        self.calls += 1
        if self.delay:
            await asyncio.sleep(self.delay)
        body = (
            self.body
            if self.body is not None
            else json.dumps({"n": self.calls, "path": scope["path"]}).encode()
        )
        await send(
            {
                "type": "http.response.start",
                "status": self.status,
                "headers": [(b"content-type", self.ctype), *self.extra],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})


def scope(path="/api/topics", qs=b"", method="GET", headers=()):
    return {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": qs,
        "headers": list(headers),
    }


def mw(app, clock=None, version=None, **cfg):
    config = ResponseCacheConfig(prefixes=cfg.pop("prefixes", ("/api/topics",)), **cfg)
    return ResponseCacheMiddleware(app, config, clock=clock or Clock(), version=version)


async def _run(m, sc):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg):
        sent.append(msg)

    await m(sc, receive, send)
    start = next(x for x in sent if x["type"] == "http.response.start")
    body = b"".join(
        x.get("body", b"") for x in sent if x["type"] == "http.response.body"
    )
    return (
        start["status"],
        {k.decode().lower(): v.decode() for k, v in start["headers"]},
        body,
    )


def call(m, sc):
    return asyncio.run(_run(m, sc))


def test_second_identical_get_is_served_from_the_cache():
    app = App()
    m = mw(app)
    s1, h1, b1 = call(m, scope())
    s2, h2, b2 = call(m, scope())
    assert app.calls == 1
    assert (s1, s2) == (200, 200) and b1 == b2
    assert h1["x-cache"] == "MISS" and h2["x-cache"] == "HIT"
    assert h2["content-length"] == str(len(b2))


def test_query_order_does_not_matter_but_values_do():
    app = App()
    m = mw(app)
    call(m, scope(qs=b"a=1&b=2"))
    call(m, scope(qs=b"b=2&a=1"))
    assert app.calls == 1
    call(m, scope(qs=b"a=1&b=3"))
    assert app.calls == 2
    assert cache_key(scope(qs=b"b=2&a=1")) == "/api/topics?a=1&b=2"


def test_a_signed_in_request_always_goes_through():
    app = App()
    m = mw(app)
    call(m, scope())
    _, h, _ = call(m, scope(headers=[(b"authorization", b"Bearer x")]))
    assert app.calls == 2 and "x-cache" not in h


def test_only_allowlisted_get_requests_are_cached():
    app = App()
    m = mw(app)
    for _ in range(2):
        call(m, scope(path="/api/geocode"))
        call(m, scope(method="POST"))
    assert app.calls == 4


def test_errors_cookies_and_non_json_are_never_stored():
    for app in (
        App(status=500),
        App(extra=[(b"set-cookie", b"s=1")]),
        App(ctype=b"text/html"),
    ):
        m = mw(app)
        call(m, scope())
        call(m, scope())
        assert app.calls == 2


def test_cache_control_is_added_for_a_cdn_unless_the_route_set_one():
    _, h, _ = call(mw(App(), ttl_s=300), scope())
    assert h["cache-control"] == "public, max-age=60, s-maxage=300"
    _, h, _ = call(mw(App(extra=[(b"cache-control", b"no-store")])), scope())
    assert h["cache-control"] == "no-store"


def test_entries_expire_after_the_ttl():
    clock = Clock()
    app = App()
    m = mw(app, clock=clock, ttl_s=300)
    call(m, scope())
    clock.t += 299
    call(m, scope())
    assert app.calls == 1
    clock.t += 2
    call(m, scope())
    assert app.calls == 2


def test_an_answer_over_the_entry_cap_is_passed_through_whole_but_not_stored():
    body = b'{"x":"' + b"a" * 2000 + b'"}'
    app = App(body=body)
    m = mw(app, max_entry_bytes=1000)
    _, _, b = call(m, scope())
    assert b == body
    call(m, scope())
    assert app.calls == 2


def test_memory_is_bounded_least_recently_used_out():
    c = ResponseCache(max_bytes=10, clock=Clock())
    e = lambda b: _Entry(200, [], b, expires=10**9)
    c.put("a", e(b"12345"))
    c.put("b", e(b"12345"))
    assert c.get("a") is not None  # a is now the most recent
    c.put("c", e(b"12345"))
    assert c.get("b") is None and c.get("a") is not None and c.get("c") is not None
    assert c.bytes == 10


def test_concurrent_misses_on_one_key_make_one_upstream_call():
    app = App(delay=0.05)
    m = mw(app)

    async def burst():
        return await asyncio.gather(*[_run(m, scope()) for _ in range(20)])

    results = asyncio.run(burst())
    assert app.calls == 1
    assert len({r[2] for r in results}) == 1
    assert sum(r[1]["x-cache"] == "MISS" for r in results) == 1


def test_disabled_or_zero_ttl_passes_everything_through():
    for cfg in ({"enabled": False}, {}):
        app = App()
        config = (
            ResponseCacheConfig.from_env(
                "NOPE_UNSET", prefixes=("/api/topics",), ttl_s=0
            )
            if not cfg
            else ResponseCacheConfig(prefixes=("/api/topics",), **cfg)
        )
        m = ResponseCacheMiddleware(app, config, clock=Clock())
        call(m, scope())
        call(m, scope())
        assert app.calls == 2


def test_from_env(monkeypatch):
    monkeypatch.setenv("T_RESPONSE_CACHE_TTL_S", "60")
    monkeypatch.setenv("T_RESPONSE_CACHE_MAX_MB", "1")
    monkeypatch.setenv("T_RESPONSE_CACHE_PREFIXES", "/a, /b")
    c = ResponseCacheConfig.from_env("T", prefixes=("/x",))
    assert (c.ttl_s, c.max_bytes, c.prefixes, c.enabled) == (
        60.0,
        1024 * 1024,
        ("/a", "/b"),
        True,
    )
    monkeypatch.setenv("T_RESPONSE_CACHE_ENABLED", "false")
    assert ResponseCacheConfig.from_env("T", prefixes=("/x",)).enabled is False


class Version:
    """#3532: a data version the test sets; counts how often it is asked; raises when told to."""

    def __init__(self, value=1):
        self.value, self.calls, self.fail = value, 0, False

    async def __call__(self):
        self.calls += 1
        if self.fail:
            raise RuntimeError("database away")
        return self.value


def test_known_version_keeps_answers_past_the_plain_ttl():
    app, clock, ver = App(), Clock(), Version()
    m = mw(app, clock=clock, version=ver, ttl_s=300, versioned_ttl_s=21600)
    call(m, scope())
    clock.t += 3600
    _, h, _ = call(m, scope())
    assert app.calls == 1 and h["x-cache"] == "HIT"
    # Browsers and CDNs can't see the version: their header keeps the plain ttl.
    assert h["cache-control"] == "public, max-age=60, s-maxage=300"


def test_a_changed_version_drops_every_answer():
    app, clock, ver = App(), Clock(), Version()
    m = mw(app, clock=clock, version=ver)
    call(m, scope())
    call(m, scope("/api/topics/x"))
    ver.value = 2
    clock.t += 61
    # #3538: a HIT doesn't ask the version, so the stored answer is still served...
    _, h, _ = call(m, scope())
    assert h["x-cache"] == "HIT" and app.calls == 2
    # ...until a miss asks it, sees the change and drops every answer.
    _, h, _ = call(m, scope("/api/topics/y"))
    assert h["x-cache"] == "MISS" and app.calls == 3
    _, h, _ = call(m, scope())
    assert h["x-cache"] == "MISS" and app.calls == 4
    _, h, _ = call(m, scope("/api/topics/x"))
    assert h["x-cache"] == "MISS" and app.calls == 5


def test_hits_never_ask_the_version():
    """#3538: N hits after a fill make 0 version calls, even long after `version_check_s`."""
    app, clock, ver = App(), Clock(), Version()
    m = mw(app, clock=clock, version=ver)
    call(m, scope())
    assert ver.calls == 1
    for _ in range(20):
        clock.t += 61
        _, h, _ = call(m, scope())
        assert h["x-cache"] == "HIT"
    assert ver.calls == 1 and app.calls == 1


def test_a_hit_on_a_failing_version_still_answers_without_asking():
    app, clock, ver = App(), Clock(), Version()
    m = mw(app, clock=clock, version=ver)
    call(m, scope())
    ver.fail = True
    clock.t += 61
    s, h, _ = call(m, scope())
    assert s == 200 and h["x-cache"] == "HIT" and ver.calls == 1


def test_version_is_asked_only_on_a_miss_at_most_once_a_minute():
    app, clock, ver = App(), Clock(), Version()
    m = mw(app, clock=clock, version=ver)
    for i in range(5):
        call(
            m, scope(f"/api/topics/{i}")
        )  # five misses within the minute: one version call
    assert ver.calls == 1 and app.calls == 5
    clock.t += 61
    call(m, scope("/api/topics/0"))  # a hit after the minute: still no call
    assert ver.calls == 1
    call(m, scope("/api/topics/new"))  # a miss after the minute: exactly one call
    assert ver.calls == 2
    call(m, scope("/api/topics/newer"))
    assert ver.calls == 2


def test_a_request_the_cache_skips_never_asks_the_version():
    app, clock, ver = App(), Clock(), Version()
    m = mw(app, clock=clock, version=ver)
    call(m, scope("/api/auth/me"))
    call(m, scope(headers=[(b"authorization", b"Bearer x")]))
    assert ver.calls == 0 and app.calls == 2


def test_concurrent_misses_ask_the_version_once():
    app, clock, ver = App(delay=0.01), Clock(), Version()
    m = mw(app, clock=clock, version=ver)

    async def go():
        return await asyncio.gather(*(_run(m, scope()) for _ in range(5)))

    asyncio.run(go())
    assert ver.calls == 1 and app.calls == 1


def test_failing_version_falls_back_to_the_plain_ttl_and_never_fails_a_request():
    app, clock, ver = App(), Clock(), Version()
    ver.fail = True
    m = mw(app, clock=clock, version=ver, ttl_s=300, versioned_ttl_s=21600)
    s, h, _ = call(m, scope())
    assert s == 200 and h["x-cache"] == "MISS"
    clock.t += 301
    _, h, _ = call(m, scope())
    assert h["x-cache"] == "MISS" and app.calls == 2


def test_versioned_ttl_from_env(monkeypatch):
    monkeypatch.setenv("T_RESPONSE_CACHE_VERSIONED_TTL_S", "7200")
    assert ResponseCacheConfig.from_env("T", prefixes=("/a",)).versioned_ttl_s == 7200.0
    monkeypatch.setenv("T_RESPONSE_CACHE_VERSIONED_TTL_S", "nope")
    assert (
        ResponseCacheConfig.from_env("T", prefixes=("/a",)).versioned_ttl_s == 21600.0
    )
