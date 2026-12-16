---
pr: 3819
branch: perf/1225-search-counts-only
title: "perf(search): counts_only mode so the home picker badges skip the slow row legs"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: perf(search): counts_only mode so the home picker badges skip the slow row legs

## Summary
This PR adds `counts_only=true` to `GET /api/search` and uses it for both of the home picker's count calls. When the flag is set, the row searches never start: their coroutines are created and then closed, so nothing is left unawaited. `type_totals` keeps only the keys that a count query actually produced, so a type with no count, or a count that timed out, is left out instead of taking its total from a row fetch capped at one. The default behaviour is unchanged, and a test pins that. The only thing not verified here is the timing on the local warehouse. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (+150 / -1, excluding the generated `api.types.ts`)
- Areas touched: api, web_app, web_docs, tests
- Commits: e4c1d2a perf(search): counts_only mode so the home picker badges skip the slow row legs
- Range reviewed: `bea129f72b9a..e4c1d2a`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time (types regenerated and committed) |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The change removes a source of invented badges (a total taken from a capped row fetch). The numbers in the tests are mocks.
- Personal data / privacy: clean. No rows are served in counts-only mode.
- Destructive or bulky data changes: clean.

## Strengths
- The change is small: the new behaviour sits behind one flag, at two points in `unified_search`.
- The key test (`counted_ok`) is the same one the #2124 failure path already uses, so "absent means unavailable" stays consistent.
- The org-type facets path is covered, and the facet call gets the same speed-up.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/search.py`: on a counts-only call the row coroutines are still built and then closed. Building the list after the flag is checked would be tidier, but the order of the `search_tasks` block makes that a bigger diff.
- The regenerated `web_app/src/lib/api.types.ts` brings in 14 lines of unrelated model drift already on main (`governing_*`, `faith_*`, `groups`). It is generated and harmless, and the PR body says so.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #1225, `perf/1225-search-counts-only` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | Uncounted types show no badge |
| Match evidence | n/a | No result tiles in counts-only mode. Normal search is unchanged |
| Docs with the change | Yes | `web_docs/docs/guides/unified-search.md` |
| Privacy | Yes | |

## Test Coverage
- `tests/test_api_search_counts_only_1225.py` has 4 tests. With the existing search suites, 43 passed locally.
- `npx tsc --noEmit`: clean.
- Not run: timing against the local warehouse on `q=health`.

## Verdict
approve-with-nits. Merge once the required checks are green.
