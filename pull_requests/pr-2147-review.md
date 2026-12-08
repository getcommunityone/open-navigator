---
pr: 2147
branch: fix/2124-search-counts-timeout
title: "fix(search): run search and counts concurrently, log real errors, and show unavailable counts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(search): run search and counts concurrently, log real errors, and show unavailable counts

## Summary
Fixes #2124 so the home page "Search in" picker counts return reliably within the 20s client timeout, failed or timed-out legs log their real exception type instead of a blank string, and unavailable counts render honestly as `—` rather than staying on grey placeholders or showing fabricated zeros. `unified_search` now dispatches `search_tasks` and `count_tasks` concurrently, omits timed-out/failed keys from `type_totals`, and skips the redundant `count_organizations` scan when `facets=org_type` is requested. `search_documents_pg` and `search_grants_pg` avoid full-state TOAST detoasting and global index walks in browse mode, and `get_db_pool()` serializes initialization with `asyncio.Lock`. Verdict is `approve-with-nits` with two minor non-blocking suggestions.

## Scope of Change
- Files changed: 6 (+529 / -245, excluding generated files)
- Areas touched: api / web_app
- Commits:
  - `28de4322` fix(search): run search and counts concurrently, log real errors, and show unavailable counts
  - `5b75e960` Merge remote-tracking branch 'origin/main' into fix/2124-search-counts-timeout
- Range reviewed: `d20124a0..5b75e960`

## CI Status
| Check | Status |
|---|---|
| CI - Build & Test / Documentation Build | Pass (41s) |
| CI - Build & Test / Detect Changed Areas | Pass (7s) |
| CodeQL / Analyze (actions) | Pass (43s) |
| CI - Build & Test / Backend Tests | Pending (re-checked before merge) |
| CI - Build & Test / Frontend Build | Pending (re-checked before merge) |
| CI - Build & Test / API Types | Pending (re-checked before merge) |
| PR conventions | Pending (satisfied by this review file) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean (regex diff scan and pre-commit `detect-secrets` / `detect-private-key` hooks passed).
- **Fabricated data in a served path:** clean. Timed-out/failed legs omit their `type_totals` key instead of reporting `0` or a capped fallback; `HomeV9.tsx` strips unrequested `organizations` from `catCountsData` and displays `—` for unavailable counts.
- **Personal data & privacy:** clean. No PII logged or persisted; OpenTelemetry spans keep low-cardinality attributes only.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, bulk files, or warehouse DDL changes.

## Strengths
- Deterministic concurrency regression test (`asyncio.Event` barrier in `tests/test_api_search_counts_timeout.py`) proves `search_tasks` and `count_tasks` execute concurrently without wall-clock flakiness.
- 2-step `top_docs` CTE in `search_documents_pg` removes >12s TOAST detoasting timeouts on state browse (`state=AL` -> <0.9s), and `WITH scoped AS MATERIALIZED` cuts `search_grants_pg` state browse from ~7.9s to ~2.2s.
- Locking `get_db_pool()` prevents concurrent cold-start requests from leaking multiple asyncpg pools.
- Follow-up performance issue for state-wide `org_type` facet counts logged separately as #2148 and linked from the PR body.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/search.py:471` (and sibling `count_*` `except Exception as e:` handlers): internal DB error logs still interpolate `{e}` directly instead of `_format_exc(e)`. Timeout paths go through the outer `unified_search` handler which uses `_format_exc(...)`, so this is non-blocking, but unifying the internal loggers would prevent blank error messages on custom bare exceptions too.
- `web_app/src/pages/HomeV9.tsx:1161`: checking `isPending || isFetching` alongside `catOpen` would guarantee zero 1-frame `—` flash if React Query ever renders a tick before `fetchStatus` transitions to `fetching`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2124-search-counts-timeout`, `Closes #2124`, issue #2124 has all 4 parts, follow-up #2148 filed and linked |
| Conventional Commits | Yes | `fix(search): ...` |
| No fabricated data | Yes | Missing `type_totals` keys render as `—`, never `0` or capped estimates |
| New Python in `packages/` | Yes | Changes are in `api/` and `tests/` only; nothing added to `scripts/` |
| dbt for transformations | Yes | Serving-layer SQL queries only; no warehouse transformations in Python |
| Naming | Yes | Existing `state_code` / `state` preserved |
| Keys | N/A | No dbt models changed |
| Calendar years | N/A | No year fields changed |
| Scope label matches filter | Yes | State/city/national params carried identically on both count queries |
| Match evidence on filtered tiles | N/A | No filtered tile rendering changed |
| Docs | N/A | No behavior/contract/UI route change requiring new docs page |
| Telemetry and logging | Yes | Existing OTel spans (`search.dispatch`, `search.counts`, `search.<type>`) preserved; `loguru` used with real error types |
| Tests | Yes | 7 new backend unit tests (38/38 passing) + new vitest assertions (6/6 passing) |
| Shared libraries | N/A | No `packages/` files changed |

## Test Coverage
- Local `pytest tests/test_api_search_counts_timeout.py tests/test_api_search_org_types.py tests/test_api_search_news.py -q`: 38 passed.
- Local `ruff check tests/test_api_search_counts_timeout.py`: all checks passed.
- Local live ASGI check against `localhost:5433` for `state=AL`: 13 non-org categories returned real counts with 1 shared pool; org facets returned in 6.49s with `organizations` cleanly omitted on timeout.
- Local `cd web_app && npx vitest run src/lib/searchCategories.test.ts && npx tsc --noEmit && npm run build`: 6/6 vitest passed, TypeScript and Vite production build succeeded.

## Verdict
`approve-with-nits` — ready to squash-merge once all required GitHub CI checks pass on the latest commit.
