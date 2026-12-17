---
pr: 4233
branch: fix/4184-corrected-search-cache
title: "fix(search): a correctly typed search is not marked corrected"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: e1b2e07fd44adf2c5ad6be4535b76a73ccefd832
verdict: approve
---

# PR Review: fix(search): a correctly typed search is not marked corrected

## Summary

A misspelled search that finds a real spelling was writing `corrected_query` and `corrected_from` on the dict the search cache stores for that spelling. The next search for the correct words then looked corrected. This PR copies that dict before setting the two fields, adds a regression test that runs the typo and then the correct spelling, and notes the behaviour in the unified search guide. The change is small, the test failed the old behaviour by construction (the cache keeps the same object), and the tests that cover it passed. Verdict: approve.

## Scope of Change

- Files changed: 3 (+21 / -4)
- Areas touched: api, web_docs
- Commits: `e1b2e07fd` fix(search): keep a spelling correction off the cached correct query
- Range reviewed: `aac65a16bd0b16196ae25d57b4765a0559e05ac5..e1b2e07fd44adf2c5ad6be4535b76a73ccefd832`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported yet on `e1b2e07fd` |
| Documentation Build | not reported yet on `e1b2e07fd` |
| Backend Tests | not reported yet on `e1b2e07fd` |
| API Types | not reported yet on `e1b2e07fd` |
| PR conventions | not reported yet on `e1b2e07fd` |

Checked with `gh pr checks 4233` before this review file was committed. Merge waits until the required checks are green on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff has no keys, tokens, passwords, or `.env` content.
- Fabricated data in a served path: clean. No new numbers in `api/` or `web_app/src/`. The test reuses the existing mocked bill count.
- Personal data: clean. The query strings are the issue's public example (`walt maddox` / `walt madddox`) inside a test. Nothing is logged with a reader identity.
- Destructive or bulky data changes: clean. No deletions, no warehouse changes, no cache files.

## Strengths

- The copy is at the one place the route mutates the cached answer (`api/routes/search.py`, the spelling retry). `api/search_cache.py` stores that dict as-is (`_store[key] = (time.monotonic(), answer)`), so a later hit returns the same correction fields. A shallow copy is enough: only the two top-level fields change.
- The new test calls the typo and then the correct spelling in one test, so the autouse cache reset cannot hide the leak. It asserts both fields are null and the bill count is still the real one.
- The guide already said a query with matches as typed is never changed. The new sentence says the cache does not undo that.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/4184-corrected-search-cache`. PR says `Closes #4184`. Issue has Problem, Done when, Contract, Read first. Story: MAP-3.2. |
| Conventional Commits | Yes | `fix(search): keep a spelling correction off the cached correct query` |
| No fabricated data | Yes | Scan above |
| New Python in `packages/` | Yes | No new `scripts/` file |
| dbt for transformations | Yes | No SQL change |
| Naming | Yes | No new columns |
| Keys | Yes | No new public model |
| Calendar years | Yes | Not touched |
| Scope label matches filter | Yes | Not touched |
| Match evidence on filtered tiles | Yes | Not touched |
| Docs | Yes | One sentence in `web_docs/docs/guides/unified-search.md` |
| Telemetry and logging | Yes | No new log line |
| Tests | Yes | `test_correct_spelling_after_a_typo_is_not_marked_corrected` |
| Shared libraries | Yes | `api/` only; spelling and search-cache tests run |

## Test Coverage

`test_correct_spelling_after_a_typo_is_not_marked_corrected` covers the results call. `counts_only` uses the same return, so it gets the same copy. Local run: `.venv/bin/pytest tests/test_api_search_spelling_4141.py tests/test_api_search_cache_4139.py -q` — 20 passed. Those tests mock every database leg. `ruff check` on the test file passed. The documentation site was not built locally.

## Verdict

approve. Nothing to change before merge. Merge only after the required checks are green on the latest commit and the branch has no conflict with main.
