---
pr: 2384
issue: 2383
branch: perf/2383-api-response-cache
title: "perf(api): cache public API answers in memory so repeat visits don't re-read Neon"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review)
verdict: approve-with-nits
---

# PR Review: perf(api): cache public API answers in memory so repeat visits don't re-read Neon

## Summary

A stdlib ASGI response cache (`core_lib.http.response_cache`) wired innermost in `api/main.py`. It keeps 200 JSON
answers to GETs on public data prefixes for 5 minutes, makes one upstream call per key under a burst, bounds memory with
an LRU, and sends `Cache-Control` with `s-maxage` for a CDN. Motivated by #2371 (Neon transfer quota used up by bot
traffic).

## Rubric

- **Issue first / branch / PR body:** #2383 has all four parts; the branch and `Closes #2383` match.
- **Where the code lives:** a library module in `packages/core-lib` with a thin wiring in `api/main.py`, as `CLAUDE.md`
  asks (nothing added to `scripts/`).
- **Privacy:** only allowlisted public prefixes are cached. Addresses, geocode, search, auth, chat and contact are
  excluded, and a test asserts it. Requests with `Authorization` always bypass, and answers with `Set-Cookie` are never
  stored. The keys are paths and public query parameters (topic, state, city), never a person's data.
- **Correctness:**
  - Per-client headers (`RateLimit-*`, CORS, `X-Request-ID`) are added by outer middleware, so they're never stored or
    replayed to another client.
  - `Content-Length` is recomputed on replay.
  - An answer that grows past the 4 MB cap mid-stream is still streamed whole to its client; it just isn't stored.
  - Entries expire on a monotonic clock.
- **Tests:** 12 library tests and 2 API wiring tests. The full backend suite passes with the cache on (4,814 passed), so
  no existing test is served another test's answer.
- **Docs:** `development/rate-limits.md` has a new section and settings rows; `deployment/neon-deployment.md` links it.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- When the first request for a key fails (for example a 500 while the database is down), the requests waiting on it each
  retry upstream instead of sharing the failure. That's no worse than before the cache, and only during an error.
  Caching errors briefly could be added later if outages show stampedes.
- The cache is per worker process. With several uvicorn workers, each one fills its own copy. That's acceptable at
  today's single worker, and the docs say so.
- Tests that fake different data behind the same public URL in the same session would now see each other's answers. If
  one appears, set `API_RESPONSE_CACHE_ENABLED=false` in that test's environment.

## Verdict

**approve-with-nits**
