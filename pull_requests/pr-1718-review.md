---
pr: 1718
branch: fix/1705-outcomes-lean-and-dc-wording
title: "fix(api): the public's lean is counted one way, and coverage says 50 states and DC"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(api): the public's lean is counted one way, and coverage says 50 states and DC

## Summary

The PR closes #1705 with its two API cases. `/api/topics/{id}/outcomes` now counts the public's lean from the same SQL
as caption-facts, so "What happened" and the headline can't differ, and the coverage endpoint says whether the District
is among its state codes, so the page reads "50 states and DC". It works: on the local warehouse, read-only, the two
endpoints return the same against, for, split and silent counts nationally and for two states. The review found
nothing blocking or important. One follow-up is filed.

## Scope of Change

- Files changed: 9 (+138 / -32 before the review's test), plus this review file
- Areas touched: api, web_app (one wording function and the types snapshot), web_docs
- Commits:
  - 97c54eff fix(api): the public's lean is counted one way, and coverage says 50 states and DC
  - a follow-up commit with one more test and this review
- Range reviewed: merge base with `main`..97c54eff

## CI Status

| Check | Status |
|---|---|
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: the three API test files with `-k "not live"`: 41 passed, 4 skipped. The endpoint's
read-only live test (`-k live`): 4 passed. `ruff check` on the changed Python: clean, apart from one `BLE001` in the
test file that was there before. `npx vitest run`: 140 files, 1,211 tests. `npx tsc --noEmit`: clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The side-by-side check read the database password from the environment; nothing is in the diff.
- Fabricated data in a served path: clean. Counts come from the marts; "50" is the served count less the District.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean. No migration, no dbt change, no write to any database. No test used
  `TEST_PG_DSN`.

## Strengths

- The public's stance is defined once (`PUBLIC_STANCE_SQL`), from the four fragments caption-facts already counts
  with, in the same order of precedence. The two endpoints can no longer drift.
- Every query binds its three arguments; nothing from the request is put into the SQL text. `place_name_sql` builds
  only from a column name and a placeholder.
- The city is passed in the same form caption-facts uses (`normalize_place_name`).
- The response keeps its keys, and its one consumer (`web_app/src/api/topicOutcomes.ts`) prints only `by_lean`, which
  is still true.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`api/routes/topic_outcomes.py`, `_PLACE` and `_PUBLIC_PLACE`.** One response now matches a city two ways: the
   public step by the whole normalized name, the other steps by the exact lower-cased name. The page shows no ratio
   between them. Follow-up: #1719.
2. **`steps.public.read`** is now every meeting with a reading, which is a wider set than the `actions` step uses.
   Nothing on the page prints it; the field's description says what it is.
3. **The public examples query had no test of its own. Added on the branch:** it must use the shared SQL, label by
   stance, and bind exactly three arguments.
4. **The mocked tests** check the SQL text and how rows map, not results. The results were checked by hand on real
   data (see the PR body); nothing automated does.
5. **`api.types.ts`** was edited by hand for one field. It matches the Pydantic model (`includes_dc?: boolean | null`).
   A full regeneration is left for its own change.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1705-outcomes-lean-and-dc-wording`; `Closes #1705`; follow-ups #1717 and #1719 |
| Conventional Commits | Yes | `fix(api): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| dbt for transformations | Yes | Both endpoints read the same marts; the shared fragment only picks among the mart's own labels, as caption-facts already did. No new logic moved into Python |
| Telemetry and logging | Yes | The routes' spans are untouched |
| Docs | Yes | Two sentences in "One number per count", `guides/data-stories.md` |
| Tests | Yes | New tests for the shared definition, the city form, the examples query and the coverage wording |
| Naming, keys, years, scope label, match evidence | n/a | No model or filter changes |

## Test Coverage

API: the shared SQL is used by `/outcomes`; rows of each stance map to opposed, supportive and mixed; the city is
normalized; the examples query; the coverage response with `includes_dc`. Frontend: "50 states and DC", "N states"
without the field, and "1 state and DC". By hand, read-only on the local warehouse: equal counts nationally
(283 / 14 / 44 / 1,487), for Texas and for Virginia. Not covered: the "What happened" screen in a browser against the
changed API.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
