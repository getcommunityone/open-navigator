---
pr: 5886
branch: feat/5884-search-type-counts
title: "feat(search): show live counts on the \"Search by type\" chips (#5884)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: Independent PR Reviewer (gemini-pro, read-only) + coordinator
verdict: approve-with-nits
---

# PR Review: feat(search): show live counts on the "Search by type" chips (#5884)

## Summary
PR #5886 restores live counts on the `"Search by type"` chips inside `HeaderSearch` (`Officials`, `Meetings`, `Events`, `Decisions`, `Towns`, `Topics`, `Nonprofits`) using `GET /api/search?counts_only=true`, enables unscoped `count_leaders` in `counts_only` mode (skipping `search_officials_pg`), updates the OpenAPI `counts_only` description (and generated `api.types.ts`) plus `searchTabCounts.ts` comment, extracts `TypeChips` in `HeaderSearch.tsx` with a space separator between label and count, keeps `"All"` and `ChosenType` count-free, omits unavailable/timed-out counts while keeping genuine `0`, and documents the behavior in `web_docs/docs/development/brand-kit.md`. On re-review at `4334cb323`, the previous Blocking issue (`placeholderData: (prev) => prev` serving stale previous-place counts across scope changes) is resolved and tested, `AbortSignal` is forwarded to `api.get`, `toLocaleString('en-US')` is explicit, unscoped `count_leaders` kwargs are asserted, and follow-up issues `#5887` (`SCRUM-3421`) and `#5888` (`SCRUM-3422`) are opened and linked for the pre-existing `count_leaders` error-returns-`0` path and Home hero vs chip label distinction. All mandatory scans are clean. **Verdict: `approve-with-nits`** (0 Blocking; 2 tracked follow-ups / 1 server-side performance note; 4 minor optional Nits). Merge once all required CI checks pass on `4334cb323`.

## Scope of Change
- Files changed: 8 non-generated code/doc/test files (+328 / -32), plus 1 generated file (`web_app/src/lib/api.types.ts`, +1 / -1) and 1 auto-generated review file (`pull_requests/pr-5886-review.md`, +58 / -0, replaced by this review)
  - `api/routes/search.py` (+4 / -3)
  - `tests/test_api_search_counts_only_1225.py` (+24 / -0)
  - `web_app/src/components/HeaderSearch.test.tsx` (+23 / -1)
  - `web_app/src/components/HeaderSearch.tsx` (+51 / -24)
  - `web_app/src/hooks/useHeaderSearchCounts.test.ts` (+110 / -0)
  - `web_app/src/hooks/useHeaderSearchCounts.ts` (+110 / -0)
  - `web_app/src/lib/searchTabCounts.ts` (+2 / -2)
  - `web_docs/docs/development/brand-kit.md` (+4 / -2)
  - `web_app/src/lib/api.types.ts` (+1 / -1, generated — scanned clean)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - `3ccca581a feat(search): show live counts on the "Search by type" chips (#5884)`
  - `2f99174b4 docs(pr-5886): auto-write rubric review [skip review]`
  - `4334cb323 fix(search): clear stale counts on scope change and forward AbortSignal (#5884)`
- Range reviewed: `8e3a2f058bfb21339a9fe40ef7014607befee07d..4334cb3233ad8d42cd332e1df8ce231094a9159f` (`origin/main..HEAD`; incremental re-review on `3ccca581a..4334cb323`)

## CI Status
Observed on `4334cb3233ad8d42cd332e1df8ce231094a9159f` immediately after push (required `CI - Build & Test` jobs had not yet posted results):

| Check | Status |
|---|---|
| Trusted author | `QUEUED` |
| Write pull_requests/pr-N-review.md | `IN_PROGRESS` |
| Analyze (actions) | `IN_PROGRESS` |
| Analyze (python) | `IN_PROGRESS` |
| Analyze (javascript-typescript) | `QUEUED` |
| Frontend Build / Backend Tests / Documentation Build / API Types | Pending start on `4334cb323` |

*(Wait for all required checks — `Trusted author`, `PR conventions`, `Frontend Build`, `Documentation Build`, `Backend Tests`, and `API Types` — to complete `SUCCESS` on the final head commit before merging.)*

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens, passwords, `.env` contents, or cookies in the diff (including `api.types.ts`).
- **Fabricated data in a served path:** clean. Sample counts (`92058`, `934`, `0`, `1407`, `86`, `85656`, `574`, `678`, `11`, `8`, `5`) appear only in test files; served code omits missing/non-finite counts (`finiteCount` returns `undefined`, `formatKindCount` returns `null`).
- **Personal data:** clean. Only aggregate integer counts are fetched and rendered; no user data stored or logged.
- **Privacy and data ethics:** clean. `LOOKING_FOR` uses `'leaders'` (`contact_official`), never `'persons'`. No enrichment, sensitive traits, minors, or scraping changes.
- **Nonprofit and neutral:** clean. Neutral labels (`Officials`, `Meetings`, `Events`, `Decisions`, `Towns`, `Topics`, `Nonprofits`); no endorsements, rankings, political positions, giving links, or loaded wording.
- **Content safety:** clean. Only integer counts are surfaced; no third-party text or media.
- **Destructive or bulky data changes:** clean. No deletions, raw data files, or warehouse DDL changes.

## Strengths
- All previous Blocking and actionable code items were addressed cleanly in `4334cb323`:
  - `placeholderData: (prev) => prev` removed from `main`, `towns`, and `orgs` (`web_app/src/hooks/useHeaderSearchCounts.ts:71-103`), preventing previous-place counts from flashing under a new place.
  - `AbortSignal` forwarded from `useQuery` into `fetchCounts` → `api.get(..., { params, signal })` (`web_app/src/hooks/useHeaderSearchCounts.ts:49-56,73,91,99`), integrating with `api.ts`'s clean cancellation path (`isCancelled: true`).
  - `api/routes/search.py:2252`, `web_app/src/lib/api.types.ts:38788`, and `web_app/src/lib/searchTabCounts.ts:8` are all updated in lockstep to document unscoped `leaders` in `counts_only` mode.
  - `TypeChips` now inserts `{' '}` before the count `<span>` (`web_app/src/components/HeaderSearch.tsx:118-123`) so `textContent`/assistive tech separate the label and count, verified in `HeaderSearch.test.tsx:39-41`.
  - `formatKindCount` explicitly formats with `'en-US'` (`web_app/src/hooks/useHeaderSearchCounts.ts:44`).
  - `tests/test_api_search_counts_only_1225.py:94,101,111` verifies exact unscoped kwargs (`{"query": None, "state": None, "city": None, "county_fips": None}`).
  - `useHeaderSearchCounts.test.ts:76-110` verifies `placeholderData === undefined`, `queryKey`/`enabled` scoping across `place` changes, and `AbortSignal` forwarding.
- Follow-ups `#5887` (`bug`, `action-item`, `OPEN`) and `#5888` (`ux-friction`, `action-item`, `OPEN`) are filed and linked in the PR body.
- Chip queries align with destination `/search` query params (`Towns` unscoped nationwide, `Nonprofits` via `org_type_totals.nonprofit`, `countyFips` superseding `city`), remain lazy (`enabled: expanded && !typing`), and keep strong teal contrast matching `brand-kit.md`.

## Findings

### 🔴 Blocking (Critical)
None. (Previous Blocking #1 — `placeholderData: (prev) => prev` in `web_app/src/hooks/useHeaderSearchCounts.ts` — is verified fixed in `4334cb323`.)

### 🟡 Should fix (Important, non-blocking)
None unresolved inside this diff:
- Previous Should fix #1 (`api/routes/search.py:2252` and `web_app/src/lib/searchTabCounts.ts:8` stale docs): **resolved** in `4334cb323` (with `api.types.ts:38788` regenerated).
- Previous Should fix #2 (`api/routes/search.py:766-769`, pre-existing `count_leaders` returning/caching `0` on DB error): **tracked** in follow-up issue `#5887` (`SCRUM-3421`, `READ-3.1`).
- Previous Should fix #3 (Home hero `57,687 local officials` / phone `57,687 officials` vs `Officials 92,058` chip label under `#5103`): **tracked** in follow-up issue `#5888` (`SCRUM-3422`, `READ-3.1`).
- Previous Should fix #4 (`AbortSignal` forwarding): **resolved** in `4334cb323`. Note for operations: `organizations&facets=org_type` (`ORG_TYPE_FACET_TIMEOUT_S = 6.0` on ~4.2M `mdm_organization` rows) still runs whenever a panel opens on a cold scope (60s negative cache on timeout); if timeouts persist in deployed environments, consider backing the unscoped/state `nonprofit` facet with a summary table or longer cache.

### 🔵 Nits / suggestions (Minor)
1. **`web_app/src/hooks/useHeaderSearchCounts.ts:5` — type-only import cycle**
   - `HeaderSearch.tsx` imports `useHeaderSearchCounts.ts`, which has `import type { LookingFor } from '../components/HeaderSearch'`. Harmless at runtime; optional to move `LookingFor` to a shared module later.
2. **`web_app/src/components/HeaderSearch.tsx:9` — unrelated import reordering**
   - `townsKey, useSearchSuggestions` flipped to `useSearchSuggestions, townsKey` with no functional effect.
3. **`web_app/src/hooks/useHeaderSearchCounts.test.ts:76-110` — mocked `useQuery` tests config, not full TanStack Query transition**
   - Good coverage of `placeholderData === undefined`, `queryKey`/`enabled`, and `AbortSignal` forwarding; note it mocks `@tanstack/react-query` rather than exercising a mounted `QueryClientProvider`. Also, no cross-surface agreement test yet asserts `useHeaderSearchCounts` params/mapping match `/search` tab counts (`AGENTS.md` #5103).
4. **Pre-existing (outside this diff): `web_app/src/components/search/SearchPanel.tsx:31` — `TypeChips` buttons render inside `role="listbox"`**
   - Not introduced by this PR; worth keeping on the radar for a future accessibility pass.

*(Previous Nits #1–#4 — chip space separator, hook query-behavior tests, unscoped `leaders_count` kwargs assertion, and explicit `'en-US'` locale — are verified fixed in `4334cb323`.)*

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/5884-search-type-counts`, PR says `Closes #5884`, Attributes table cites Epic `READ`, Story `READ-3.1`, Jira `SCRUM-3416`; follow-ups filed as `#5887` (`bug`, `action-item`) and `#5888` (`ux-friction`, `action-item`). |
| Conventional Commits | Yes (note) | `feat(search): ...` and `fix(search): ...` follow Conventional Commits (no co-author trailer on the branch commits; only required if an agent wrote them). |
| No fabricated data | Yes | Clean; missing/non-finite/timed-out counts stay omitted. |
| New Python in `packages/` | Yes | No files added in `scripts/`. |
| dbt for transformations | Yes | No SQL transformation logic added in Python. |
| Naming / Keys / Calendar years | Yes | N/A. |
| Scope label matches filter | Yes | `placeholderData` removed; counts stay omitted while a new place loads; `countyFips` supersedes `city` consistently; `Towns` stays nationwide to match its destination. |
| Our numbers always match (#5103) | Partial (tracked) | All 7 chips match their destination `/search` tabs. Home hero vs `Officials` chip mismatch is tracked in `#5888`; `count_leaders` error-returns-`0` is tracked in `#5887`; cross-surface agreement test noted as Nit #3. |
| Match evidence on filtered tiles | Yes | N/A (no result tiles or `dangerouslySetInnerHTML`). |
| Docs | Yes | `web_docs/docs/development/brand-kit.md`, `api/routes/search.py:2252`, `web_app/src/lib/api.types.ts:38788`, and `web_app/src/lib/searchTabCounts.ts:8` all match. |
| Telemetry and logging | Yes | Reuses `search.count_leaders` and `search.counts` OpenTelemetry spans. |
| Tests | Yes | Backend regression test checks empty row legs, exact unscoped kwargs, and `type_totals`; frontend tests cover mapping, formatting (`en-US`), `TypeChips` spacing/omission/zero handling, `placeholderData === undefined`, scoping, and `AbortSignal` forwarding. |
| Shared libraries | Yes | No changes in `packages/`. |

## Test Coverage
- **Covered:**
  - `tests/test_api_search_counts_only_1225.py`: unscoped `counts_only=true&types=leaders` skips `search_officials_pg`, passes `{"query": None, "state": None, "city": None, "county_fips": None}`, returns `type_totals.leaders`, and leaves `results` empty.
  - `web_app/src/hooks/useHeaderSearchCounts.test.ts`: `kindCountsFromResponses`, `formatKindCount` (`en-US`), `placeholderData === undefined`, `queryKey`/`enabled` scoping across `place` changes, and `AbortSignal` forwarding.
  - `web_app/src/components/HeaderSearch.test.tsx`: `TypeChips` active/inactive counts with space separator, genuine `0`, omitted missing counts, and count-free `"All"`.
- **Not covered (minor):**
  - Mounted `QueryClientProvider` transition test and cross-surface `/search` agreement test (Nit #3).
- **Run locally by reviewer:** None (strictly read-only review; no `pytest`, `ruff`, `tsc`, or `vitest` invoked). Coordinator reported on `4334cb323`: `pytest` 14 passed, `ruff check` clean, `vitest` 2/2 files (24/24 tests) passed, and `eslint --max-warnings 0` clean on all 5 touched TS/TSX files (`tsc --noEmit` covered by CI `Frontend Build`).

## Verdict
**`approve-with-nits`**

No Blocking issues remain. Once all required GitHub CI checks pass on the final commit (including after committing this review file), PR #5886 is ready to squash-merge. Follow-ups `#5887` and `#5888` track the two out-of-scope pre-existing/label items.
