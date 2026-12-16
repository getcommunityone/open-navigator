---
pr: 3743
branch: feat/373-logistic-minutes
title: "feat(learn): logistic regression example on minutes publishing, for students"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: feat(learn): logistic regression example on minutes publishing, for students

## Summary
Adds a small, readable package CLI that fits a logistic regression on a real label from a `public` mart. It prints
the class balance, a baseline, odds ratios and test-set metrics, and refuses to fit on too few rows. The test uses a
synthetic frame kept in the test, with a known direction of effect. The students' guide links to it. Approve with
nits.

## Scope of Change
- Files changed: 4 (module + `__init__`, test, guide)
- Areas touched: packages (llm) / web_docs
- Commits: feat(learn): logistic regression example on minutes publishing, for students
- Range reviewed: `origin/main..feat/373-logistic-minutes`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Synthetic numbers live only in the test; the CLI prints only fitted values from real rows, or refuses.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The label mart covers only crawled SuiteOne cities (one row per government with 5 or more minutes), so the CLI will probably refuse today. That is the honest outcome, and the guide says so. A richer label (for example from `event_meeting_document`) could follow once a student wants it.
- `scikit-learn` comes in transitively in CI (it is declared in `packages/llm/pyproject.toml`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/373-...`, `Closes #373` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | test fixture stays in the test |
| New Python in `packages/` | ✅ | `python -m llm.learn.logistic_minutes` |
| Reads `public` only | ✅ | |
| Docs | ✅ | for-students.md |
| Tests | ✅ | 5 tests |

## Test Coverage
`pytest packages/llm/tests/test_logistic_minutes_373.py` (5 passed). Not run against the warehouse.

## Verdict
approve-with-nits: merge when the required checks are green.
