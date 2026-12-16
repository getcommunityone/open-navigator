---
pr: 3935
branch: feat/3242-public-obituary-api
title: "feat(api): free public obituary API and RSS feed with open CORS"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 8)
verdict: approve-with-nits
---

# PR Review: feat(api): free public obituary API and RSS feed with open CORS

## Summary

Adds the free public obituary API (a list with filters and search, a detail route by id or slug) and an RSS 2.0 feed. All three serve published notices only, and each item is built field by field, so private columns can't ride along. A small ASGI middleware outside the site's `CORSMiddleware` gives these paths `Access-Control-Allow-Origin: *` without credentials. The tests show every other route keeps the allowlist. The paths have a 100/minute per-IP rule. Tests cover the served app on SQLite and the Postgres search path. Verdict: approve-with-nits. The only open Done-when item is the W3C feed validation, which needs a deployed feed, so the PR says `Refs`.

## Scope of Change

- Files changed: 9 (+~650 / -2, no generated files)
- Areas touched: api, web_app (vite proxy), web_docs, nginx config, tests
- Commits: `2c69dcc` feat(api): free public obituary API and RSS feed with open CORS (#3242)
- Range reviewed: `origin/main..2c69dcc`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at time of writing |
| Documentation Build | pending |
| Backend Tests | pending (local: `tests` and `packages/core-lib/tests` all pass, db tests included) |
| API Types | pending (adds two schema routes; no frontend consumer) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No constants. Test notices are synthetic and live in tests only.
- Personal data: `submitted_text` (deferred, never selected into an answer), `submitter_email`, `privacy_flags` and the review columns are not in `PublicObituary`. `test_private_fields_never_appear` checks the list, search, detail-by-slug, detail-by-id and feed answers for both the field names and the values. Only published, unremoved notices are served, and the families released them under an open licence (#3239's rights check).
- Privacy and data ethics: clean. No scraping and no contact.
- Destructive or bulky data changes: none.

## Strengths

- The CORS change is scoped by path and sits outside the restrictive middleware, so the allowlist logic in `api/origins.py` is untouched.
- 404 is the same for "not published" and "doesn't exist", so the API doesn't reveal that pending notices exist.
- Search results carry a verbatim `ts_headline` passage, as `api/CLAUDE.md` requires.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `api/public_cors.py`: the prefix `/api/v1/public` opens CORS for any future route under it. That is intended (it is the public namespace), but a new private route must never go there.
- The W3C validator run is still to do once the feed is deployed. It is noted in the PR, on the issue and in the doc.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3242-public-obituary-api`; `Refs #3242` (one item remains) |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | API routes and middleware belong in `api/` |
| Match evidence on filtered results | Yes | `match_snippet` from `ts_headline` |
| Docs | Yes | `obituary-module.md` section |
| Telemetry and logging | Yes | Span on the list route; loguru |
| Tests | Yes | 11 + 2 |

## Test Coverage

Run locally: the new tests, the full root suite and core-lib. Not run: `npx tsc` (only `vite.config.ts` gained a proxy entry; no TS consumer changed) and the live W3C validator.

## Verdict

approve-with-nits. Merge when the required checks are green.
