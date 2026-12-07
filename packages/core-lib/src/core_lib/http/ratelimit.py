"""Per-IP rate limits, IP blocklist and client-IP resolution for ASGI apps (FastAPI, Starlette, MCP over HTTP).

Standard library only, so any service in the repo can use it. In production nginx is the outer guard
(`.huggingface/nginx.conf`: limit_req, limit_conn, geo blocklist); this middleware is the friendly, per-route
policy behind it, and the only guard when the app runs without nginx.

- Token bucket per (client IP, rule). A rule matches by path prefix; the longest prefix wins.
- Over the limit: 429 JSON with Retry-After and RateLimit-* headers. Blocked IP: 403 JSON.
- The client IP comes from X-Forwarded-For only when the direct peer is a trusted proxy (loopback by default),
  read right to left, so a client cannot spoof it by sending its own header.
- The resolved IP replaces scope["client"], so request.client.host and logs show the real caller.
- Limits live in memory, per process: with several workers each keeps its own buckets.

Configuration is from environment variables with a prefix (API_ for the web API, MCP_ for the MCP server):

  {P}_RATE_LIMIT_ENABLED   true | false (default true)
  {P}_RATE_LIMIT_DEFAULT   default rule, "<requests>/<second|minute|hour>[ burst <n>]" (default "120/minute burst 120")
  {P}_RATE_LIMIT_RULES     extra rules, "<path-prefix>=<spec>;..." (replaces the built-in rules when set)
  {P}_RATE_LIMIT_EXEMPT    path prefixes never limited, comma separated
  {P}_IP_BLOCKLIST         IPs/CIDRs to refuse, comma or newline separated
  {P}_IP_BLOCKLIST_FILE    file of IPs/CIDRs (one per line, # comments); re-read when it changes
  {P}_IP_ALLOWLIST         IPs/CIDRs never limited (default loopback: in-container callers such as the MCP server)
  {P}_TRUSTED_PROXIES      peers whose X-Forwarded-For is believed (default loopback)
"""

from __future__ import annotations

import ipaddress
import json
import math
import os
import re
import time
from collections.abc import Awaitable, Callable, Iterable, MutableMapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
Scope = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

LOOPBACK = "127.0.0.0/8,::1/128"
_PERIODS = {
    "second": 1.0,
    "s": 1.0,
    "minute": 60.0,
    "min": 60.0,
    "m": 60.0,
    "hour": 3600.0,
    "h": 3600.0,
}
_SPEC = re.compile(r"^\s*(\d+)\s*/\s*([a-z]+)\s*(?:burst\s+(\d+))?\s*$", re.IGNORECASE)


def parse_networks(text: str | None) -> list[Network]:
    """IPs and CIDRs from comma/newline separated text; '#' starts a comment. Bad entries are logged and skipped."""
    nets: list[Network] = []
    for line in (text or "").splitlines():
        for item in line.split("#", 1)[0].split(","):
            item = item.strip()
            if not item:
                continue
            try:
                nets.append(ipaddress.ip_network(item, strict=False))
            except ValueError:
                logger.warning("rate limit: ignoring bad IP/CIDR {!r}", item)
    return nets


def _parse_ip(
    value: str | None,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not value:
        return None
    value = value.strip()
    if value.startswith("[") and "]" in value:  # [v6]:port
        value = value[1 : value.index("]")]
    elif value.count(":") == 1:  # v4:port
        value = value.split(":", 1)[0]
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        return ip.ipv4_mapped
    return ip


def _in(
    ip: ipaddress.IPv4Address | ipaddress.IPv6Address, nets: Iterable[Network]
) -> bool:
    return any(ip.version == n.version and ip in n for n in nets)


def resolve_client_ip(scope: Scope, trusted_proxies: Iterable[Network]) -> str:
    """The caller's IP: the direct peer, or, when the peer is a trusted proxy, the rightmost untrusted address in
    X-Forwarded-For (falling back to X-Real-IP). Returns "unknown" when there is no usable address."""
    trusted = list(trusted_proxies)
    client = scope.get("client")
    peer = _parse_ip(client[0]) if client else None
    if peer is None or not _in(peer, trusted):
        return str(peer) if peer else "unknown"
    headers = {
        k.decode("latin-1").lower(): v.decode("latin-1")
        for k, v in scope.get("headers") or []
    }
    hops = [h for h in (headers.get("x-forwarded-for") or "").split(",") if h.strip()]
    for hop in reversed(hops):
        ip = _parse_ip(hop)
        if ip is None:
            break
        if not _in(ip, trusted):
            return str(ip)
    real = _parse_ip(headers.get("x-real-ip"))
    return str(real) if real else str(peer)


def mask_ip(ip: str) -> str:
    """The IP with its host part zeroed (/24 for IPv4, /48 for IPv6), for logs that should not hold full IPs."""
    addr = _parse_ip(ip)
    if addr is None:
        return ip
    prefix = 24 if addr.version == 4 else 48
    return (
        str(ipaddress.ip_network(f"{addr}/{prefix}", strict=False).network_address)
        + f"/{prefix}"
    )


@dataclass(frozen=True)
class Rule:
    """`limit` requests per `period` seconds, sustained, with up to `burst` at once."""

    name: str
    limit: int
    period: float
    burst: int

    @property
    def rate(self) -> float:
        return self.limit / self.period

    @property
    def policy(self) -> str:
        return f"{self.limit};w={int(self.period)};burst={self.burst}"

    @classmethod
    def parse(cls, name: str, spec: str) -> Rule:
        m = _SPEC.match(spec)
        if not m or m.group(2).lower() not in _PERIODS:
            raise ValueError(
                f"bad rate limit spec {spec!r}; expected e.g. '120/minute burst 60'"
            )
        limit = int(m.group(1))
        if limit < 1:
            raise ValueError(f"rate limit must be at least 1: {spec!r}")
        burst = int(m.group(3)) if m.group(3) else limit
        return cls(
            name=name,
            limit=limit,
            period=_PERIODS[m.group(2).lower()],
            burst=max(burst, 1),
        )


@dataclass
class _Bucket:
    tokens: float
    updated: float


@dataclass
class RateLimitConfig:
    enabled: bool = True
    default: Rule = field(
        default_factory=lambda: Rule.parse("default", "120/minute burst 120")
    )
    rules: dict[str, Rule] = field(default_factory=dict)  # path prefix -> rule
    exempt: tuple[str, ...] = ()
    blocklist: list[Network] = field(default_factory=list)
    blocklist_file: Path | None = None
    allowlist: list[Network] = field(default_factory=lambda: parse_networks(LOOPBACK))
    trusted_proxies: list[Network] = field(
        default_factory=lambda: parse_networks(LOOPBACK)
    )

    @classmethod
    def from_env(
        cls,
        prefix: str,
        *,
        default: str = "120/minute burst 120",
        rules: dict[str, str] | None = None,
        exempt: Iterable[str] = (),
        env: MutableMapping[str, str] | None = None,
    ) -> RateLimitConfig:
        """Read {prefix}_* variables (see the module docstring). `default`, `rules` and `exempt` are the
        service's built-in policy, used when the matching variable is unset."""
        env = os.environ if env is None else env

        def get(name: str) -> str | None:
            value = env.get(f"{prefix}_{name}")
            return value if value is None or value.strip() else None

        rule_specs = dict(rules or {})
        if (raw := get("RATE_LIMIT_RULES")) is not None:
            rule_specs = {}
            for part in raw.split(";"):
                if part.strip():
                    path, _, spec = part.partition("=")
                    rule_specs[path.strip()] = spec.strip()
        exempt_raw = get("RATE_LIMIT_EXEMPT")
        blocklist_file = get("IP_BLOCKLIST_FILE")
        return cls(
            enabled=(get("RATE_LIMIT_ENABLED") or "true").strip().lower()
            not in {"0", "false", "no", "off"},
            default=Rule.parse("default", get("RATE_LIMIT_DEFAULT") or default),
            rules={path: Rule.parse(path, spec) for path, spec in rule_specs.items()},
            exempt=tuple(p.strip() for p in exempt_raw.split(",") if p.strip())
            if exempt_raw
            else tuple(exempt),
            blocklist=parse_networks(get("IP_BLOCKLIST")),
            blocklist_file=Path(blocklist_file) if blocklist_file else None,
            allowlist=parse_networks(get("IP_ALLOWLIST") or LOOPBACK),
            trusted_proxies=parse_networks(get("TRUSTED_PROXIES") or LOOPBACK),
        )

    def rule_for(self, path: str) -> Rule:
        best = ""
        for prefix in self.rules:
            if path.startswith(prefix) and len(prefix) > len(best):
                best = prefix
        return self.rules[best] if best else self.default


class RateLimiter:
    """The bookkeeping: buckets per (ip, rule) and the blocklist, with a clock that tests can replace."""

    max_tracked = 100_000

    def __init__(
        self, config: RateLimitConfig, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.config = config
        self.clock = clock
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._file_nets: list[Network] = []
        self._file_mtime: float | None = None
        self._file_checked = -math.inf

    def is_blocked(self, ip: str) -> bool:
        addr = _parse_ip(ip)
        if addr is None:
            return False
        self._reload_blocklist_file()
        return _in(addr, self.config.blocklist) or _in(addr, self._file_nets)

    def is_allowlisted(self, ip: str) -> bool:
        addr = _parse_ip(ip)
        return addr is not None and _in(addr, self.config.allowlist)

    def hit(self, ip: str, rule: Rule) -> tuple[bool, int, float]:
        """Take one token. Returns (allowed, tokens left, seconds until the next token)."""
        now = self.clock()
        key = (ip, rule.name)
        bucket = self._buckets.get(key)
        if bucket is None:
            if len(self._buckets) >= self.max_tracked:
                self._prune(now)
            bucket = self._buckets[key] = _Bucket(tokens=float(rule.burst), updated=now)
        else:
            bucket.tokens = min(
                float(rule.burst), bucket.tokens + (now - bucket.updated) * rule.rate
            )
            bucket.updated = now
        if bucket.tokens >= 1.0:
            bucket.tokens -= 1.0
            return True, int(bucket.tokens), 0.0
        return False, 0, (1.0 - bucket.tokens) / rule.rate

    def _prune(self, now: float) -> None:
        """Drop buckets that have refilled (they hold no state); if that is not enough, drop the oldest half."""
        rules = {self.config.default.name: self.config.default} | {
            r.name: r for r in self.config.rules.values()
        }
        for key, b in list(self._buckets.items()):
            rule = rules.get(key[1], self.config.default)
            if b.tokens + (now - b.updated) * rule.rate >= rule.burst:
                del self._buckets[key]
        if len(self._buckets) >= self.max_tracked:
            oldest = sorted(self._buckets.items(), key=lambda kv: kv[1].updated)
            for key, _ in oldest[: len(oldest) // 2]:
                del self._buckets[key]

    def _reload_blocklist_file(self) -> None:
        path = self.config.blocklist_file
        now = self.clock()
        if path is None or now - self._file_checked < 30:
            return
        self._file_checked = now
        try:
            mtime = path.stat().st_mtime
        except OSError:
            if self._file_mtime is not None:
                logger.warning(
                    "rate limit: blocklist file {} is gone; keeping the last list", path
                )
            return
        if mtime != self._file_mtime:
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                logger.warning(
                    "rate limit: cannot read blocklist file {} ({}); keeping the last list",
                    path,
                    exc,
                )
                return
            self._file_nets = parse_networks(text)
            self._file_mtime = mtime
            logger.info(
                "rate limit: loaded {} blocked networks from {}",
                len(self._file_nets),
                path,
            )


def _json(
    status: int, body: dict[str, Any], headers: list[tuple[bytes, bytes]]
) -> tuple[dict, dict]:
    payload = json.dumps(body).encode()
    start = {
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(payload)).encode()),
            *headers,
        ],
    }
    return start, {"type": "http.response.body", "body": payload}


class RateLimitMiddleware:
    """ASGI middleware: resolve the client IP, refuse blocked IPs, apply the per-route token bucket."""

    def __init__(
        self,
        app: ASGIApp,
        config: RateLimitConfig | None = None,
        *,
        limiter: RateLimiter | None = None,
        service: str = "api",
    ) -> None:
        self.app = app
        self.limiter = limiter or RateLimiter(config or RateLimitConfig())
        self.service = service
        self._last_logged: dict[str, float] = {}

    @property
    def config(self) -> RateLimitConfig:
        return self.limiter.config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        ip = resolve_client_ip(scope, self.config.trusted_proxies)
        client = scope.get("client")
        scope["client"] = (ip, client[1] if client else 0)
        scope.setdefault("state", {})["client_ip"] = ip
        path = scope.get("path") or "/"

        if self.limiter.is_blocked(ip):
            self._log_once(ip, f"rate limit: blocked {ip} {path}")
            await self._send(
                scope,
                send,
                403,
                {
                    "error": "forbidden",
                    "detail": "Access from this address is blocked.",
                },
                [],
            )
            return
        if (
            not self.config.enabled
            or ip
            == "unknown"  # no usable peer address: in-process test clients, unix sockets
            or self.limiter.is_allowlisted(ip)
            or scope.get("method") == "OPTIONS"
            or any(path.startswith(p) for p in self.config.exempt)
        ):
            await self.app(scope, receive, send)
            return

        rule = self.config.rule_for(path)
        allowed, remaining, wait = self.limiter.hit(ip, rule)
        limit_headers = [
            (b"ratelimit-policy", rule.policy.encode()),
            (b"ratelimit-limit", str(rule.burst).encode()),
            (b"ratelimit-remaining", str(remaining).encode()),
        ]
        if not allowed:
            retry = max(1, math.ceil(wait))
            self._log_once(ip, f"rate limit: 429 {ip} {path} rule={rule.name}")
            await self._send(
                scope,
                send,
                429,
                {
                    "error": "rate_limited",
                    "detail": f"Too many requests. Limit {rule.limit} per {int(rule.period)} s; retry in {retry} s.",
                    "retry_after": retry,
                },
                [(b"retry-after", str(retry).encode()), *limit_headers],
            )
            return

        async def send_with_headers(message: MutableMapping[str, Any]) -> None:
            if message["type"] == "http.response.start":
                message = dict(message)
                message["headers"] = [*message.get("headers", []), *limit_headers]
            await send(message)

        await self.app(scope, receive, send_with_headers)

    async def _send(
        self, scope: Scope, send: Send, status: int, body: dict, headers: list
    ) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        start, payload = _json(status, body, headers)
        await send(start)
        await send(payload)

    def _log_once(self, ip: str, message: str) -> None:
        """Log a refusal at most once a minute per IP, so a flood cannot flood the log."""
        now = time.monotonic()
        if now - self._last_logged.get(ip, -math.inf) >= 60:
            if len(self._last_logged) > 10_000:
                self._last_logged.clear()
            self._last_logged[ip] = now
            logger.warning(message)
