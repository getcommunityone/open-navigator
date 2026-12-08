---
pr: 2333
branch: feat/2280-api-rate-limits-ip-blocking
title: "feat(api): per-IP rate limits, IP blocklist and real client-IP logging"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review, read-only subagent + verification)
head_sha: 7eaf7803
verdict: approve-with-nits
---

# PR Review: feat(api): per-IP rate limits, IP blocklist and real client-IP logging

## Summary

This adds per-IP rate limits, an IP blocklist and real client-IP logging in two layers. nginx is the outer flood guard (`limit_req`, `limit_conn`, `geo`, `real_ip`). Behind it, a stdlib-only ASGI middleware (`core_lib.http.ratelimit`) applies friendly per-route limits. Closes #2280.

I reviewed the first version as request-changes because of one personal-data finding. The fix commit `7eaf7803` resolves it, and the rest are fixed or recorded below.

## Scope of Change

- `.huggingface/nginx.conf`, `.huggingface/start.sh`, `.huggingface/ip-blocklist.txt`, `Dockerfile.huggingface`
- `api/main.py` (middleware wiring and request-log client IP)
- `packages/core-lib/src/core_lib/http/ratelimit.py`, `packages/core-lib/tests/test_ratelimit.py`
- `web_docs/docs/development/rate-limits.md`

## CI Status

All checks pass on the first head except PR conventions, which failed only because this review file was missing. Local checks:

- 12 rate-limit tests pass.
- `nginx -t` passes on nginx 1.26.
- A Docker behaviour test passed:
  - a blocked IP gets 403;
  - a spoofed left-hand `X-Forwarded-For` is ignored;
  - a JSON 429 comes back after the burst;
  - other IPs are unaffected.
- The API test subset has 13 failures. All are warehouse data-drift checks, and they fail the same way with `API_RATE_LIMIT_ENABLED=false`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean.
- **Destructive data changes:** clean.
- **Personal data:** one finding (F1), fixed.

## Strengths

- **Two layers:** nginx stops floods before Python, and the middleware gives per-route limits with standard `RateLimit-*` / `Retry-After` headers. Both read the same blocklist file.
- **Careful client-IP handling:** only trusted proxies are believed, `X-Forwarded-For` is read right to left, and IPv4-mapped IPv6 is normalised.
- **Testable:** the middleware is stdlib-only with an injectable clock and tests.

## Findings

### 🔴 Blocking (Critical)

- **F1 (fixed in 7eaf7803).** `.huggingface/nginx.conf` logged the full `$request`, query string included, next to the newly resolved real client IP. A query to `/api/geocode/search?q=<address>` would have left a home address beside the visitor's IP. The API log also defaulted to full IPs.
  - **Fix:** nginx now logs method and path only, and `API_LOG_CLIENT_IP` defaults to `masked`.

### 🟡 Should fix (Important)

- **F2 (mitigated, verify after deploy).** If Hugging Face's proxy connects from outside the trusted private ranges, every visitor shares one limit. The proxy's source range can't be observed before deploy.
  - The docs now give the kill switch (`API_RATE_LIMIT_ENABLED=false`) and the post-deploy log check.

### 🔵 Nit (Minor)

- **F3 (fixed):** the nginx 429 location dropped the server-level security headers. They are now repeated there.
- **F4 (fixed):** the unused `mcp` limit zone is removed.
- **F5 (fixed):** the auto-review written for the superseded #2282 is removed.
- **F6 (fixed):** an unreadable blocklist file now keeps the last list instead of returning 500s. A test was added.

## Verdict

**approve-with-nits.** No blocking findings remain. After deploy, check that `/app/logs/nginx-access.log` shows many different client IPs (F2).
