import asyncio
import json

import pytest
from core_lib.http.ratelimit import (
    RateLimitConfig,
    RateLimiter,
    RateLimitMiddleware,
    Rule,
    mask_ip,
    parse_networks,
    resolve_client_ip,
)

LOOP = parse_networks("127.0.0.0/8,::1")


def scope(path="/api/x", client=("203.0.113.5", 1234), headers=(), method="GET"):
    return {
        "type": "http",
        "method": method,
        "path": path,
        "client": client,
        "headers": [(k.encode(), v.encode()) for k, v in headers],
    }


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def call(mw, sc):
    """Run the middleware once; return (status, headers dict, body, what the app saw)."""
    seen = {}
    sent = []

    async def app(s, receive, send):
        seen["client"] = s["client"]
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def receive():
        return {"type": "http.request"}

    async def send(m):
        sent.append(m)

    mw.app = app
    asyncio.run(mw(sc, receive, send))
    start = sent[0]
    headers = {k.decode(): v.decode() for k, v in start["headers"]}
    return start["status"], headers, sent[1]["body"], seen


def test_rule_parse():
    r = Rule.parse("x", "120/minute burst 30")
    assert (r.limit, r.period, r.burst) == (120, 60.0, 30)
    assert Rule.parse("x", "5/s").burst == 5
    with pytest.raises(ValueError):
        Rule.parse("x", "lots")
    with pytest.raises(ValueError):
        Rule.parse("x", "5/fortnight")


def test_parse_networks_skips_comments_and_bad_entries():
    nets = parse_networks(
        "# header\n198.51.100.0/24  # bad bot\n2001:db8::/32, not-an-ip\n10.0.0.1"
    )
    assert [str(n) for n in nets] == ["198.51.100.0/24", "2001:db8::/32", "10.0.0.1/32"]


def test_client_ip_ignores_forwarded_for_from_untrusted_peer():
    sc = scope(headers=[("x-forwarded-for", "1.2.3.4")])
    assert resolve_client_ip(sc, LOOP) == "203.0.113.5"


def test_client_ip_from_trusted_proxy_takes_rightmost_untrusted_hop():
    # A client that sends its own X-Forwarded-For only adds entries on the left.
    sc = scope(
        client=("127.0.0.1", 5),
        headers=[("x-forwarded-for", "6.6.6.6, 198.51.100.7, 127.0.0.1")],
    )
    assert resolve_client_ip(sc, LOOP) == "198.51.100.7"
    sc = scope(client=("127.0.0.1", 5), headers=[("x-real-ip", "198.51.100.8")])
    assert resolve_client_ip(sc, LOOP) == "198.51.100.8"
    assert resolve_client_ip(scope(client=("127.0.0.1", 5)), LOOP) == "127.0.0.1"
    assert resolve_client_ip(scope(client=None), LOOP) == "unknown"


def test_mask_ip():
    assert mask_ip("198.51.100.77") == "198.51.100.0/24"
    assert mask_ip("2001:db8:1:2::9") == "2001:db8:1::/48"


def test_bucket_allows_burst_then_refills():
    clock = Clock()
    lim = RateLimiter(RateLimitConfig(), clock=clock)
    rule = Rule.parse("r", "60/minute burst 3")
    assert [lim.hit("a", rule)[0] for _ in range(4)] == [True, True, True, False]
    allowed, _, wait = lim.hit("a", rule)
    assert not allowed and wait == pytest.approx(1.0)
    assert lim.hit("b", rule)[0]  # other IPs have their own bucket
    clock.t += 1.0
    assert lim.hit("a", rule)[0]


def test_middleware_returns_429_with_retry_after_and_sets_client():
    cfg = RateLimitConfig(default=Rule.parse("default", "60/minute burst 2"))
    mw = RateLimitMiddleware(None, limiter=RateLimiter(cfg, clock=Clock()))
    sc = lambda: scope(
        client=("127.0.0.1", 9), headers=[("x-forwarded-for", "198.51.100.7")]
    )
    status, headers, _, seen = call(mw, sc())
    assert status == 200 and seen["client"] == ("198.51.100.7", 9)
    assert headers["ratelimit-remaining"] == "1"
    call(mw, sc())
    status, headers, body, seen = call(mw, sc())
    assert status == 429 and headers["retry-after"] == "1" and not seen
    assert json.loads(body)["error"] == "rate_limited"


def test_rules_by_longest_prefix_exempt_and_allowlist():
    cfg = RateLimitConfig(
        default=Rule.parse("default", "100/minute"),
        rules={
            "/api/search": Rule.parse("/api/search", "1/minute"),
            "/api/search/x": Rule.parse("/api/search/x", "5/minute"),
        },
        exempt=("/api/health",),
    )
    mw = RateLimitMiddleware(None, limiter=RateLimiter(cfg, clock=Clock()))
    assert call(mw, scope("/api/search?q"))[0] == 200
    assert call(mw, scope("/api/search"))[0] == 429
    assert call(mw, scope("/api/search/x"))[0] == 200  # its own, longer rule
    assert call(mw, scope("/api/other"))[0] == 200
    for _ in range(3):
        assert call(mw, scope("/api/health"))[0] == 200
    for _ in range(3):  # loopback is allowlisted by default (in-container callers)
        assert call(mw, scope("/api/search", client=("127.0.0.1", 1)))[0] == 200


def test_blocklist_env_and_file(tmp_path):
    f = tmp_path / "blocklist.txt"
    f.write_text("192.0.2.0/24\n")
    cfg = RateLimitConfig.from_env(
        "API", env={"API_IP_BLOCKLIST": "198.51.100.9", "API_IP_BLOCKLIST_FILE": str(f)}
    )
    clock = Clock()
    mw = RateLimitMiddleware(None, limiter=RateLimiter(cfg, clock=clock))
    assert call(mw, scope(client=("198.51.100.9", 1)))[0] == 403
    status, _, body, seen = call(mw, scope(client=("192.0.2.44", 1)))
    assert status == 403 and json.loads(body)["error"] == "forbidden" and not seen
    assert call(mw, scope(client=("203.0.113.1", 1)))[0] == 200
    # The file is re-read when it changes (checked at most every 30 s).
    f.write_text("203.0.113.0/24\n")
    import os

    os.utime(f, (1, 1))
    clock.t += 31
    assert call(mw, scope(client=("203.0.113.1", 1)))[0] == 403
    assert call(mw, scope(client=("192.0.2.44", 1)))[0] == 200


def test_from_env_rules_and_disable():
    cfg = RateLimitConfig.from_env(
        "MCP",
        default="10/minute",
        rules={"/a": "1/minute"},
        env={
            "MCP_RATE_LIMIT_RULES": "/b=2/second burst 4; /c=3/hour",
            "MCP_TRUSTED_PROXIES": "10.0.0.0/8",
        },
    )
    assert set(cfg.rules) == {"/b", "/c"} and cfg.rules["/b"].burst == 4
    assert cfg.default.limit == 10 and [str(n) for n in cfg.trusted_proxies] == [
        "10.0.0.0/8"
    ]
    off = RateLimitConfig.from_env("API", env={"API_RATE_LIMIT_ENABLED": "false"})
    mw = RateLimitMiddleware(None, off)
    for _ in range(200):
        assert call(mw, scope())[0] == 200


def test_no_usable_peer_address_is_not_limited():
    mw = RateLimitMiddleware(
        None,
        limiter=RateLimiter(
            RateLimitConfig(default=Rule.parse("d", "1/minute")), clock=Clock()
        ),
    )
    for _ in range(3):
        assert call(mw, scope(client=("testclient", 50000)))[0] == 200


def test_unreadable_blocklist_file_keeps_the_last_list(tmp_path):
    f = tmp_path / "blocklist.txt"
    f.write_text("192.0.2.0/24\n")
    clock = Clock()
    lim = RateLimiter(RateLimitConfig(blocklist_file=f), clock=clock)
    assert lim.is_blocked("192.0.2.1")
    f.write_bytes(b"\xff\xfe bad")
    import os

    os.utime(f, (5, 5))
    clock.t += 31
    assert lim.is_blocked("192.0.2.1")
