---
pr: 4079
branch: feat/3031-usage-step-label
title: "feat(llm): label usage rows with the launcher step for per-step budgets"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(llm): label usage rows with the launcher step for per-step budgets

## Summary
Usage rows now carry the launcher `step` (from `LLM_USAGE_STEP`, which the analyze launcher sets for its worker), and the
bronze load gains the column. `check_budget(step=…)` / `--step` look up `LLM_BUDGET_USD_<STEP>` first and compare that
step's own spend, so a per-step limit finally works in the launcher. The reviewer verified the scope selection, the
bronze column order and the bash, and found nothing blocking. Its should-fix, that `step` defaulting from the
environment could change another job's limit, is pinned with a test and documented. That only happens when the
launched step has a limit of its own, which is the intended behaviour. Verdict: approve with nits.

## Scope of Change
- Files changed: 7 (+~260 / -10), plus this review
- Areas touched: packages (llm, scrapers launcher script), tests, web_docs
- Commits: b512571 feat(llm): label usage rows with the launcher step for per-step budgets; the review commit (tests, doc and this file)
- Range reviewed: `e4c39dc60..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read on the head commit before merge |
| Documentation Build | read on the head commit before merge |
| Backend Tests | read on the head commit before merge |
| API Types | read on the head commit before merge |
| PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The step is a label such as `analyze-light`; no key or value is logged.
- Fabricated data: clean. Test spend figures stay in tests.
- Personal data: clean.
- Destructive data changes: none. `ADD COLUMN IF NOT EXISTS step text` on bronze only adds a column.

## Strengths
- The launcher test runs the real `analyze_one` and checks that the step reaches both the budget check and the worker.
- Lookup order (step, then stage, then the daily total) keeps every existing stage limit working.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Addressed: `budget.py` `check_budget`: `step` defaults from `LLM_USAGE_STEP`, so a job that passes only `stage`
  (`openpublica_question_side.py`) inside a launched step would use that step's limit, if the step has one. That is the
  intended reading, since the call is spend in that step. It is now pinned
  (`test_an_env_step_without_its_own_limit_leaves_a_stage_limit_alone`) and written in `llm-spending-budget.md`.
### 🔵 Nits / suggestions (Minor)
- Documented and tested: rows from before the label have no `step`, so on the first day a step's limit undercounts that
  step's earlier spend. The daily and monthly totals still count them
  (`test_rows_from_before_the_step_label_count_only_toward_the_totals`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3031-…`, `Refs #3031`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | Changes in `packages/llm`; nothing in `scripts/` |
| dbt for transformations | n/a | No SQL logic |
| Naming / Keys / Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `llm-spending-budget.md` |
| Telemetry and logging | ✅ | loguru unchanged |
| Tests | ✅ | 16 new (12 + 4 launcher) |
| Shared libraries | ✅ | Whole `packages/llm/tests` plus the analyze guard tests ran before commit (1,295 passed) |

## Test Coverage
Local: `pytest packages/llm/tests tests/test_analyze_step_label_3031.py tests/test_analyze_budget_guard_3031.py` passed;
`ruff` clean on the new files. No paid call was made.

## Verdict
approve-with-nits: merge once the four required checks are green.
