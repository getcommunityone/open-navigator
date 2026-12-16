---
pr: 3918
branch: feat/3031-budget-openpublica-jev
title: "feat(llm): budget guard in the Open Publica rewrite and Jev screen"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(llm): budget guard in the Open Publica rewrite and Jev screen

## Summary
The PR adds the #3031 spending-budget guard to the two Open Publica paid paths. The rewrite now checks before each
Claude batch, and the Jev screen checks before each meeting. At the default budget of 0 neither job opens a client.
When a request doesn't fit the budget, the job stops cleanly with `STOP: budget: skipped: …` and exits 0.

The reviewer found one Important issue: rewrite batches already submitted but not yet collected weren't counted, so
a second `submit` before `collect` could spend the budget again. It is fixed in dff8809, with a test. What remains
are minor notes, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 4 (+439 / -48, excluding this review)
- Areas touched: packages (llm), web_docs
- Commits:
  - 0052a42 feat(llm): budget guard in the Open Publica rewrite and Jev screen
  - 7549ccf docs(pr-3918): auto-write rubric review [skip review]
  - dff8809 fix(llm): count uncollected rewrite batches against the budget
- Range reviewed: `origin/main...dff8809`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys; at budget 0 no client is made, so no key is read.
- **Fabricated data:** clean. When a model has no sourced price, its estimate is 0, not an invented price. The test
  prices live only in the test file.
- **Personal data:** clean.
- **Destructive data changes:** clean. The DB writes (rewrite batch insert, Jev upsert) are unchanged. The only new
  SQL is a read: `SELECT sum(request_count) … WHERE collected_at IS NULL`.

## Strengths
- Model and stage names match the usage rows. `jev-latest` maps to the `jev-` monthly line, and the rows' stages
  are `openpublica_rewrite` and `openpublica_jev_screen`, so the step limits work for these paths.
- The loops are moved into `send_batches()` and `screen_rows()` without changing behaviour, which makes them
  testable with no network or database. A 401/402/403 from Jev still raises.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed in dff8809.** `rewrite.py` `send_batches`: `committed` started at 0 on every run, and a batch's usage is
  logged only at collect. So repeated `submit` runs before `collect` could each spend the full daily budget. The
  reviewer traced this through `collect`. Requests in uncollected batches now count at the run's average worst case
  (`pending_requests`), and `test_rewrite_counts_requests_in_uncollected_batches` covers it.

### 🔵 Nits / suggestions (Minor)
- **Fixed in dff8809.** `jev_screen.py` `run`: the new early returns (no rows, budget stop) left out `cost_usd`.
  It now defaults to 0.0 outside a dry run.
- `jev_screen.py` `run` checks the first row's budget before `screen_rows` checks it again. The first check is
  there so no client is made at budget 0; a comment now says so. The cost is one extra log scan.
- `chunk_worst_usd` estimates input at `chars // 4` with no margin. That is acceptable, because every request's
  full `MAX_TOKENS` of output is counted.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3031-…`; `Refs #3031` (a partial slice); the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer on agent commits |
| No fabricated data | ✅ | An unpriced model's estimate is 0, not a guess |
| New Python in `packages/` | ✅ | `packages/llm` only |
| dbt for transformations | ✅ | No transformation SQL |
| Naming / Keys / Calendar years | n/a | |
| Docs | ✅ | `llm-spending-budget.md`, new section and "Where it stands" |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 10 new tests, each would fail without the guard |
| Shared libraries | ✅ | llm package tests run (below) |

## Test Coverage
I ran these locally on Python 3.11 with the CI install: `test_openpublica_budget_3031.py` (10),
`test_openpublica_rewrite.py`, `test_openpublica_jev_screen.py`, `test_usage_budget_3031.py`,
`test_jev_no_public_questions_3043.py` and `tests/test_analyze_budget_guard_3031.py`. All passed. `ruff check` is
clean on the changed files.

The `submit()`/`run()` database wiring has no test: it needs Postgres, and the logic it calls is unit-tested.

## Verdict
**approve-with-nits.** The Important finding is fixed. Merge once the required checks are green.
