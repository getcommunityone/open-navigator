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
        App(extra=[(b"cache-control", b"no-store")]),
        App(ctype=b"text/html"),
    ):
        m = mw(app)
        call(m, scope())
        call(m, scope())
        assert app.calls == 2


def test_cache_control_is_added_for_a_cdn_unless_the_route_set_one():
    _, h, _ = call(mw(App(), ttl_s=300), scope())
    assert h["cache-control"] == "public, max-age=60, s-maxage=300, stale-while-revalidate=300"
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
    assert h["cache-control"] == "public, max-age=60, s-maxage=300, stale-while-revalidate=300"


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


def test_exact_paths_match_only_themselves():
    """#3540: an exact path is cached; a longer path under it is not (/api/stats vs /api/stats/search)."""
    app = App()
    m = mw(app, prefixes=(), exact=("/api/stats",))
    for _ in range(2):
        call(m, scope("/api/stats"))
    assert app.calls == 1
    for _ in range(2):
        _, h, _ = call(m, scope("/api/stats/search", qs=b"q=x"))
    assert app.calls == 3 and "x-cache" not in h
    call(m, scope("/api/statsx"))
    call(m, scope("/api/statsx"))
    assert app.calls == 5


def test_exclude_vetoes_a_prefix_or_exact_match_and_the_answer_is_never_stored():
    """#3540: live stance votes sit under the /api/stance prefix and must never be stored."""
    app = App()
    exclude = (r"^/api/stance/packs/[^/]+/(results|choice-results)$",)
    m = mw(app, prefixes=("/api/stance",), exclude=exclude)
    for path in ("/api/stance/packs/p1/results", "/api/stance/packs/p1/choice-results"):
        for _ in range(2):
            _, h, _ = call(m, scope(path))
            assert "x-cache" not in h
    assert app.calls == 4 and len(m.cache) == 0
    # The pack itself, and the pack list, are still cached.
    for _ in range(2):
        call(m, scope("/api/stance/packs/p1"))
        call(m, scope("/api/stance/packs"))
    assert app.calls == 6 and len(m.cache) == 2
    # An exclude also vetoes an exact path.
    app2 = App()
    m2 = mw(app2, prefixes=(), exact=("/api/x",), exclude=(r"^/api/x$",))
    call(m2, scope("/api/x"))
    call(m2, scope("/api/x"))
    assert app2.calls == 2


def test_config_matches_and_normalises_lists():
    c = ResponseCacheConfig(prefixes=["/a/"], exact=["/b"], exclude=[r"/a/secret$"])
    assert (c.prefixes, c.exact, c.exclude) == (("/a/",), ("/b",), (r"/a/secret$",))
    assert c.matches("/a/x") and c.matches("/b")
    assert not c.matches("/a/secret") and not c.matches("/b/x") and not c.matches("/c")
    assert c == ResponseCacheConfig(prefixes=("/a/",), exact=("/b",), exclude=(r"/a/secret$",))


def test_exact_and_exclude_from_env(monkeypatch):
    c = ResponseCacheConfig.from_env("T", prefixes=("/x",), exact=("/e",), exclude=(r"^/x/no$",))
    assert (c.exact, c.exclude) == (("/e",), (r"^/x/no$",))
    monkeypatch.setenv("T_RESPONSE_CACHE_EXACT", "/a, /b")
    monkeypatch.setenv("T_RESPONSE_CACHE_EXCLUDE", r"^/x/also$, ^/x/too$")
    c = ResponseCacheConfig.from_env("T", prefixes=("/x",), exact=("/e",), exclude=(r"^/x/no$",))
    # Exact paths from the environment replace the built-in list; excludes add to it, so a safety exclude stays.
    assert c.exact == ("/a", "/b")
    assert c.exclude == (r"^/x/no$", r"^/x/also$", r"^/x/too$")
    assert c.enabled and not c.matches("/x/no") and not c.matches("/x/too") and c.matches("/x/yes")


def test_a_bad_exclude_regex_turns_the_cache_off(monkeypatch):
    monkeypatch.setenv("T_RESPONSE_CACHE_EXCLUDE", "([unclosed")
    c = ResponseCacheConfig.from_env("T", prefixes=("/x",))
    assert c.enabled is False
    app = App()
    m = ResponseCacheMiddleware(app, c, clock=Clock())
    call(m, scope("/x"))
    call(m, scope("/x"))
    assert app.calls == 2


def test_shared_disk_cache_serves_second_worker_and_prunes_on_version_change(tmp_path):
    """#3537: worker 1 writes to shared_dir (MISS); worker 2 reads SHARED then HIT; version change prunes old files."""
    wall = Clock()
    wall.t = 1_700_000_000.0
    ver = {"v": 1}

    async def get_version():
        return ver["v"]

    app1, app2 = App(), App()
    cfg = ResponseCacheConfig(prefixes=("/api/topics",), shared_dir=str(tmp_path), shared_max_mb=1.0)
    w1 = ResponseCacheMiddleware(app1, cfg, clock=Clock(), version=get_version, wall_clock=wall)
    w2 = ResponseCacheMiddleware(app2, cfg, clock=Clock(), version=get_version, wall_clock=wall)

    st1, hdr1, body1 = call(w1, scope("/api/topics/data-centers"))
    assert st1 == 200 and hdr1["x-cache"] == "MISS"
    assert app1.calls == 1

    # Worker 2 has an empty memory cache, so it reads from the shared store without calling app2.
    st2, hdr2, body2 = call(w2, scope("/api/topics/data-centers"))
    assert st2 == 200 and hdr2["x-cache"] == "SHARED"
    assert body2 == body1 and app2.calls == 0

    # Worker 2's next call is an in-memory HIT.
    st3, hdr3, _ = call(w2, scope("/api/topics/data-centers"))
    assert st3 == 200 and hdr3["x-cache"] == "HIT"
    assert app2.calls == 0

    # Data version changes -> a miss on worker 1 prunes old-version files from shared_dir.
    ver["v"] = 2
    w1.clock.t += cfg.version_check_s + 1
    st4, hdr4, _ = call(w1, scope("/api/topics/other"))
    assert st4 == 200 and hdr4["x-cache"] == "MISS"
    cache_files = list(tmp_path.glob("*.cache"))
    assert len(cache_files) == 1


def test_shared_disk_cache_respects_size_bound_and_never_stores_private_responses(tmp_path):
    """#3537: shared_dir evicts oldest entries over shared_max_mb and skips non-cacheable responses."""
    wall = Clock()
    wall.t = 1_700_000_000.0
    # Tiny cap (~500 bytes) so only one ~300-byte response fits at a time.
    app = App(body=b'{"x":"' + b"a" * 280 + b'"}')
    cfg = ResponseCacheConfig(
        prefixes=("/api/topics",),
        shared_dir=str(tmp_path),
        shared_max_mb=500 / (1024 * 1024),
    )
    w = ResponseCacheMiddleware(app, cfg, clock=Clock(), wall_clock=wall)
    call(w, scope("/api/topics/one"))
    call(w, scope("/api/topics/two"))
    assert len(list(tmp_path.glob("*.cache"))) == 1

    # Requests with Authorization are never written to shared_dir.
    before = {p.name for p in tmp_path.glob("*.cache")}
    call(w, scope("/api/topics/private", headers=[(b"authorization", b"Bearer secret")]))
    assert {p.name for p in tmp_path.glob("*.cache")} == before


def test_shared_cache_config_from_env(monkeypatch, tmp_path):
    """#3537: API_RESPONSE_CACHE_SHARED_DIR defaults under tempdir, empty disables it, SHARED_MAX_MB parses."""
    monkeypatch.delenv("T_RESPONSE_CACHE_SHARED_DIR", raising=False)
    monkeypatch.delenv("T_RESPONSE_CACHE_SHARED_MAX_MB", raising=False)
    c_default = ResponseCacheConfig.from_env("T", prefixes=("/x",))
    assert c_default.shared_dir is not None and "open-navigator-response-cache-t" in c_default.shared_dir
    assert c_default.shared_max_mb == 256.0

    monkeypatch.setenv("T_RESPONSE_CACHE_SHARED_DIR", "")
    c_off = ResponseCacheConfig.from_env("T", prefixes=("/x",))
    assert c_off.shared_dir is None

    monkeypatch.setenv("T_RESPONSE_CACHE_SHARED_DIR", str(tmp_path))
    monkeypatch.setenv("T_RESPONSE_CACHE_SHARED_MAX_MB", "64")
    c_custom = ResponseCacheConfig.from_env("T", prefixes=("/x",))
    assert c_custom.shared_dir == str(tmp_path)
    assert c_custom.shared_max_mb == 64.0


def test_shared_disk_cache_ops_do_not_block_event_loop(tmp_path, monkeypatch):
    """#3479: SharedDiskCache get/put/prune_other_versions run in a worker thread, not on the loop."""
    import threading
    import time

    ver = {"v": 1}

    async def get_version():
        return ver["v"]

    cfg = ResponseCacheConfig(prefixes=("/api/topics",), shared_dir=str(tmp_path), shared_max_mb=1.0)
    m = ResponseCacheMiddleware(App(), cfg, clock=Clock(), version=get_version, wall_clock=Clock())
    assert m.shared is not None

    seen_threads: dict[str, int] = {}
    loop_thread_id: int | None = None
    orig_get = m.shared.get
    orig_put = m.shared.put
    orig_prune = m.shared.prune_other_versions

    def slow_get(*args, **kwargs):
        seen_threads["get"] = threading.get_ident()
        time.sleep(0.05)
        return orig_get(*args, **kwargs)

    def slow_put(*args, **kwargs):
        seen_threads["put"] = threading.get_ident()
        time.sleep(0.05)
        return orig_put(*args, **kwargs)

    def slow_prune(*args, **kwargs):
        seen_threads["prune"] = threading.get_ident()
        time.sleep(0.05)
        return orig_prune(*args, **kwargs)

    monkeypatch.setattr(m.shared, "get", slow_get)
    monkeypatch.setattr(m.shared, "put", slow_put)
    monkeypatch.setattr(m.shared, "prune_other_versions", slow_prune)

    async def run():
        nonlocal loop_thread_id
        loop_thread_id = threading.get_ident()
        ticks = 0

        async def ticker():
            nonlocal ticks
            for _ in range(8):
                await asyncio.sleep(0.015)
                ticks += 1

        t = asyncio.create_task(ticker())
        await _run(m, scope("/api/topics/a"))
        ver["v"] = 2
        m.clock.t += cfg.version_check_s + 1
        await _run(m, scope("/api/topics/b"))
        await t
        return ticks

    ticks = asyncio.run(run())
    assert ticks == 8
    assert seen_threads.keys() == {"get", "put", "prune"}
    assert all(tid != loop_thread_id for tid in seen_threads.values())


def test_an_answer_read_before_a_version_change_is_never_stored_5947(tmp_path):
    """A publish while an answer is being read: its reader gets it, and nobody else does, from memory or disk."""
    app = App(delay=0.05)
    m = mw(app, shared_dir=str(tmp_path / "shared"))
    m.set_version("v1")

    async def go():
        first = asyncio.create_task(_run(m, scope()))
        await asyncio.sleep(0.01)
        waiting = asyncio.create_task(_run(m, scope()))
        await asyncio.sleep(0.01)
        m.set_version("v2")
        return await first, await waiting, await _run(m, scope())

    (_, h1, b1), (_, _, b2), (_, h3, b3) = asyncio.run(go())
    assert h1["x-cache"] == "MISS" and json.loads(b1)["n"] == 1
    assert json.loads(b2)["n"] == 2  # it waited for the first, and asked again itself
    assert h3["x-cache"] == "MISS" and json.loads(b3)["n"] == 3


def test_a_parameter_given_twice_is_a_readers_own_list_and_is_never_stored_5947():
    app = App()
    m = mw(app, bypass_repeated_params=("place",))
    for qs in (b"place=a&place=b", b"place=a&kinds=topic&pl%61ce=b", b"place=&place=b"):
        for _ in range(2):
            _, h, _ = call(m, scope(qs=qs))
            assert "x-cache" not in h and "cache-control" not in h, qs
    assert app.calls == 6
    call(m, scope(qs=b"place=a&kinds=topic"))
    _, h, _ = call(m, scope(qs=b"place=a&kinds=topic"))
    assert h["x-cache"] == "HIT" and app.calls == 7


def test_a_short_pattern_inside_a_long_prefix_keeps_the_plain_ttl_5947():
    c = ResponseCacheConfig(prefixes=("/api/j/",), short_patterns=(r"^/api/j/[^/]+/bodies$",))
    assert c.is_short("/api/j/x/bodies") and c.matches("/api/j/x/bodies")
    assert c.matches("/api/j/x/districts") and not c.is_short("/api/j/x/districts")
