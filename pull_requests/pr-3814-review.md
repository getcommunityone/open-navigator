---
pr: 3814
branch: perf/3408-outcomes-concurrent-drilled-map
title: "perf(home): drilled map colours from the state's own read; /outcomes runs its queries concurrently"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: Explore subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: perf(home): drilled map colours from the state's own read; /outcomes runs its queries concurrently

## Summary
This PR covers part of #3408 (Refs, not Closes). On the Comments layer, a drilled state's map now takes its colour from the state's own `question-readings` read and never waits for the national read. `/api/topics/{topic}/outcomes` now runs its independent step queries at the same time, each on its own pooled connection, with at most 4 per request. The first review pass found a real flash: under Official votes, Officials vs. public or `?spoke=`, the case was decided by `paint`, which stays null until the national read arrives. Commit c9a7992 fixed it by deciding on the layer the reader asked for. The second finding, a state with no side getting a row, was fixed in the same commit. One nit remains. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 8 (+290 / -79, before this review file)
- Areas touched: api, web_app, web_docs, tests
- Commits:
  - 3bf6274 perf(home): drilled map colours from the state's own read; /outcomes runs its queries concurrently
  - c9a7992 fix(home): decide the drilled map's own-read case by the asked layer, not the national paint
- Range reviewed: `bea129f72b9a..c9a7992`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time (no response model changed) |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The new numbers are test stand-ins inside `*.test.ts` and `tests/`. `OUTCOMES_CONCURRENCY = 4` is a connection limit, not data.
- Personal data / privacy: clean. No new fields are served, and `redact_response` still wraps `/outcomes`.
- Destructive or bulky data changes: clean.

## Strengths
- The drilled state's row uses the same colour rule as `readsStance` (divided, thin and squares). The national squares are unchanged.
- The connection gate and the pool cannot deadlock: `q` takes the gate and then one connection, and nothing holds a connection while it waits for another.
- Response values match the old sequential code: the `or []` defaults, the meetings fallback to the transcript SQL, the coverage checks, and the data-centre `lean_covered = True` are all kept.

## Findings
### 🔴 Blocking (Critical)
None remaining. The flash on the votes, divergence and spoke layers (`useQuestionReads.tsx`, which keyed on `!paint`) was traced to `layerPaint` and `spokePaint` returning null without national data, and was fixed in c9a7992 (the check is now `ownStateOnly = mapState && layer === 'public' && !askedSpoke`).

### 🟡 Should fix (Important, non-blocking)
None remaining. `drilledStateStance` returned a row for a state with no side, which would have changed `hasStance`. It now returns null in that case, and a test covers it (c9a7992).

### 🔵 Nits / suggestions (Minor)
- `api/routes/topic_outcomes.py`, both `asyncio.gather` calls: when a query fails with an error other than UndefinedTable, the other tasks are not cancelled. They finish and release their connections (`async with`), so nothing leaks, and the request still returns 503. A TaskGroup would cancel them sooner.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #3408, `perf/3408-...` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | No placeholder figures. A state with no read draws no colour |
| Docs with the change | Yes | `site-look-and-navigation.md` has a #3408 decision section |
| dbt for transformations | n/a | No SQL logic moved into Python |
| Privacy | Yes | Nothing new served |
| Trends are shares | n/a | |

## Test Coverage
- `pytest tests/test_api_topic_outcomes.py`: 17 passed, 4 skipped (the skipped tests need the warehouse). New tests check that queries overlap but stay at or under the cap, on both the live path and the mart path, and that an empty step asks for no examples.
- `npx vitest run src/components/home src/hooks`: 47 files, 502 tests passed. New tests cover the drilled row coming from the state's own read, a stale national "for" never colouring the drilled state, no row for a state with no side, and the shape and squares props split.
- `npx tsc --noEmit` and eslint on the changed files: clean. `ruff check`: the only finding is a pre-existing BLE001 in an untouched test helper.
- Not run (needs the local site): the before/after table of bytes and cold time to first byte for AL and GA. It stays open on #3408.

## Verdict
approve-with-nits. Merge once the required checks are green.
