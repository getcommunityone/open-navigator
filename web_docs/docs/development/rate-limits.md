---
title: Rate limits, IP blocking and IP logging
description: Per-IP limits on the public API and MCP server (nginx outer guard plus friendly per-route limits in the API), how to block an IP, what is logged, and every setting.
---

# Rate limits, IP blocking and IP logging

The public API (`/api/...`) and the MCP server are free to use. Limits keep them fast for everyone: a normal
visitor, app or AI assistant never meets them, and a runaway script gets a clear `429` telling it when to retry.

## The limits

Each limit is per client IP address.

| Path | Friendly limit (the API) | Outer guard (nginx) |
|---|---|---|
| `/api/*` (default) | 120 requests a minute, bursts of 120 | 20 a second, bursts of 100, 30 open connections |
| `/api/search` | 60 a minute, bursts of 30 | 5 a second, bursts of 20 |
| `/api/document/proxy` | 30 a minute, bursts of 15 | 5 a second, bursts of 20 |
| `/api/chat/meetings` | 20 a minute, bursts of 5 | 5 a second, bursts of 20 |
| `/api/contact/submit` | 10 a minute, bursts of 3 | as `/api/*` |
| `/mcp` (when deployed) | set by the MCP server (`MCP_RATE_LIMIT_*`) | 5 a second |

These are never limited: `/health`, `/api/health`, `/api/ready`, page loads, static files, and callers inside the container
(loopback), such as the MCP server reading the API.

### What a client sees

Every API response carries the limit that applied:

```
RateLimit-Policy: 120;w=60;burst=120
RateLimit-Limit: 120
RateLimit-Remaining: 117
```

Over the limit, the response is `429 Too Many Requests` with a `Retry-After` header (seconds) and a JSON body:

```json
{"error": "rate_limited", "detail": "Too many requests. Limit 60 per 60 s; retry in 2 s.", "retry_after": 2}
```

A well-behaved client waits `Retry-After` seconds and tries again. The MCP server does this itself.

## How it is built

We use what is already in the container rather than adding a gateway:

1. **nginx** (`.huggingface/nginx.conf`) is the front door of the Hugging Face Space. It is a standard open-source
   gateway with rate limiting (`limit_req`, `limit_conn`), IP blocking (`geo`) and access logs built in. It is
   the outer flood guard: its limits are high, and it refuses floods before they reach Python.
2. **The API middleware** (`core_lib.http.ratelimit`, wired in `api/main.py`) applies the friendly per-route
   limits above, adds the `RateLimit-*` headers, and is the only guard when the API runs without nginx (local
   development, tests, another host). It has no dependencies beyond the standard library.

### Why not Kong, APISIX, Tyk or KrakenD?

They are good open-source API gateways, but each is another service to run, configure and upgrade. Our API is one
FastAPI process behind one nginx in one container. What they would add (API keys, quotas per key, a developer
portal, analytics) only matters once we issue API keys. If we do, Kong or APISIX (both built on nginx) are the
natural next step, and the nginx limits move into their config. A CDN or WAF in front (Cloudflare and similar)
is the other option, for attacks bigger than one container can absorb. The steps for Cloudflare's free plan, with a US and Canada
challenge and edge caching, are in [Cloudflare in front of the Space](../deployment/cloudflare.md) (#2385).

### The client IP

The Space is reached only through Hugging Face's proxy, so the address nginx sees is the proxy's. nginx takes the
real caller from `X-Forwarded-For`, trusting only private ranges and reading right to left, so a client cannot
pretend to be someone else by sending its own `X-Forwarded-For`. nginx then passes just the resolved IP to the
API, which trusts `X-Forwarded-For` only from loopback (`API_TRUSTED_PROXIES`).

**If that goes wrong,** every visitor shares one limit and the site starts answering `429`. The quick fix is
`API_RATE_LIMIT_ENABLED=false` in the Space's variables (it restarts with the API limits off); then add the proxy's
range with `set_real_ip_from` and redeploy.

**Check after each deploy that changes this:** the nginx access log should show many different client IPs. If
every line shows the same private address, Hugging Face's proxy connects from a range nginx does not trust, and
everyone shares one limit. Add that range with `set_real_ip_from`.

## Blocking an IP

Add the address or range to `.huggingface/ip-blocklist.txt`, with the date and the reason:

```
198.51.100.0/24   # 2026-12-07 scraper ignoring 429s
```

Both nginx and the API refuse it with `403` on every path. nginx reads the file when the container starts; the
API re-reads it within 30 seconds of a change. For a block that must apply without a rebuild, set
`API_IP_BLOCKLIST` (comma separated) in the Space's variables; the Space restarts with it.

Block a range only after the limits have failed: they already stop most abuse, and a blocked range can hold
innocent people (a school, a library, a mobile carrier).

## IP logging

- **nginx** writes `/app/logs/nginx-access.log`: client IP, time, method and path (never the query string, which
  can hold what a visitor typed, such as an address), status, bytes, response time, whether a
  limit applied (`limit=PASSED|DELAYED|REJECTED`), user agent, the proxy's address (`peer=`), the raw
  `X-Forwarded-For` and the request id.
- **The API** logs each request with the client's network only (`/24` for IPv4, `/48` for IPv6). Set
  `API_LOG_CLIENT_IP=full` for the full IP or `off` for none. nginx keeps the full IP, which blocking needs.
- Refusals (`429`, `403`) are logged at most once a minute per IP, so a flood cannot flood the log.

An IP address is personal data in many places. We keep IPs only to stop abuse, only in these logs, and they go
when the container restarts (the Space's disk is not persistent). Do not copy them into the warehouse,
analytics or issues. If logs are ever shipped somewhere that keeps them, set a retention limit there.

## Settings

All are environment variables. `API_` is the web API; the MCP server reads the same names with `MCP_`.

| Variable | Default | Meaning |
|---|---|---|
| `API_RATE_LIMIT_ENABLED` | `true` | `false` turns the API limits off (the blocklist still applies) |
| `API_RATE_LIMIT_DEFAULT` | `120/minute burst 120` | the default limit: `<n>/<second\|minute\|hour>[ burst <n>]` |
| `API_RATE_LIMIT_RULES` | the table above | per-path limits: `/api/search=60/minute burst 30;/api/x=10/minute`; replaces the built-in rules |
| `API_RATE_LIMIT_EXEMPT` | health, page shell, static | path prefixes never limited, comma separated |
| `API_IP_BLOCKLIST` | none | IPs/CIDRs refused with 403, comma separated |
| `API_IP_BLOCKLIST_FILE` | `.huggingface/ip-blocklist.txt` in the image | file of IPs/CIDRs, one per line |
| `API_IP_ALLOWLIST` | loopback | IPs/CIDRs never limited |
| `API_TRUSTED_PROXIES` | loopback | peers whose `X-Forwarded-For` is believed |
| `API_LOG_CLIENT_IP` | `masked` | `masked`, `full` or `off` |

The API limits are kept in memory in each process. The Space runs one API process, so that is exact; with more
processes or replicas, each keeps its own count (nginx still limits the total per container).
