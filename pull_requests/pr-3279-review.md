---
pr: 3279
branch: perf/2539-topic-places-fast
title: "perf(api): topic places read in parallel and cached 15 min (#2539)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: fc3c35ab908a6ec5ef092214414080ab9b228742
verdict: approve
---

# PR Review: perf(api): topic places read in parallel and cached 15 min (#2539)

## Summary

Automated review (#648) for PR #3279 on `perf/2539-topic-places-fast`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_topic_places.py`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `fc3c35ab908a`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Coordinator review

- I read the plan finding: there is no index problem. The fix runs the five reads after `resolve` at the same time, so a request waits for the slowest read instead of all five in a row. The response shape and parameters are unchanged.
- Pool: each request now takes 4 connections from the shared asyncpg pool at once (max 20). Repeat calls are served from the new 15-minute cache and the existing 300 s HTTP cache. Saturation would need about 5 concurrent cold drills, which is acceptable for this site. `/api/money-flow` already reads in parallel the same way.
- Freshness: the cache never stores the unavailable outline, and a rebuilt mart shows within 15 minutes or at an API restart. `TOPIC_PLACES_CACHE_TTL_S=0` turns the cache off.
- Remaining risk, written down in the PR rather than hidden: outliers on the first call after a restart, and the live p95 check after deploy. That is why the PR says `Refs`, so #2539 stays open for the live measurement.
- 141 passed, 6 skipped. An autouse fixture clears the cache between tests.

Verdict: approve-with-nits.
