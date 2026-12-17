---
pr: 4274
issue: 4162
branch: fix/4162-search-tab-timed-out-count
title: "fix(search): keep a result tab whose count timed out"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(search): keep a result tab whose count timed out

Closes #4162. Backend: one new response field in `api/routes/search.py`. Frontend: a new pure module
`web_app/src/lib/searchTabState.ts` wired into `UnifiedSearch.tsx`. Two docs pages, two new test files.

## Summary
`/api/search` now returns `timed_out_types` (the Contract's exact name), listing the requested types whose list
query hit `SUBSEARCH_TIMEOUT_S`. The page keeps the tab of an asked-for type whose count is missing, showing "—",
still hides a count of 0, and shows "This search took too long" with Try again instead of "No results found" when
the active tab's list timed out.

## Done when, line by line
- A type asked for with no count keeps its tab, with no number ("—"): ✅ `buildResultTabs` / `formatTabCount`
  tests in `searchTabState.test.ts`.
- A type whose count is 0 is still hidden: ✅ tested.
- A timed-out list says it took too long and offers to try again, not "no results": ✅ `resultListState` returns
  `timed_out` before `empty`, tested; backend `timed_out_types` tested with a faked hanging list and count
  (`tests/test_api_search_timed_out_types_4162.py`), plus a non-timeout failure (not named) and the no-timeout case.
- Tests cover the three cases: ✅. Both test files failed before the fix for the right reason.

## Rubric
- Fabricated data: none. A missing count shows "—", never a number; a 0 stays a real 0.
- Privacy / personal data: no change. The field holds only type keys.
- API contract: `/api/search` has no response model, so the OpenAPI schema and `api.types.ts` don't change; `tsc --noEmit` is clean.
- Docs with the change: `web_docs/docs/development/search-cache-and-query-budget.md` and `web_docs/docs/guides/unified-search.md`.
- Scope label and match-evidence rules: tab labels unchanged.

## Findings
### 🔴 Blocking
- None.

### 🟡 Should fix
- None.

### 🔵 Nits
- The Try again wiring in `UnifiedSearch.tsx` has no component test; the pure state helper it reads is tested.
- `timed_out_types` names list timeouts only. A count-only timeout (the `counts_only` tab-counts call) is visible to
  the page only as a missing key, which is what the Contract asks for.
- Pre-existing lint debt (10 `no-explicit-any` in `UnifiedSearch.tsx`, 188 ruff findings in `search.py`) is unchanged.

## Not verified
- Not viewed in a browser, and not run against the real warehouse; the timeout is faked.

## Verdict
approve-with-nits
