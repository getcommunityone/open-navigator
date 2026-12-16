---
pr: 4010
branch: feat/3031-per-meeting-budget-check
title: "feat(usage): check the spending budget before each meeting in the transcript analysis"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve
---

# PR Review: feat(usage): check the spending budget before each meeting in the transcript analysis

## Summary
The transcript analysis now asks the spending budget before every meeting's Part 1 call and ends the run cleanly
when the next meeting doesn't fit, so a long jurisdiction can't run past the daily or monthly limit. It only ever
prevents spend; it adds no paid call. Gemini and transcript-only runs are left out, with the reason in the code and
the doc. Tests cover the check, the default-zero refusal and a run stopping mid-list. Approve.

## Scope of Change
- Files changed: 4 ( 4 files changed, 150 insertions(+), 3 deletions(-))
- Areas touched: packages (llm), web_docs
- Commits: 519387d65 feat(usage): check the spending budget before each meeting in the transcript analysis
- Range reviewed: `2edbf72d5..519387d65`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read from the PR before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean. Destructive data changes: clean.

## Strengths
- Reuses `check_budget` and the launcher's `STOP: budget:` line, so logs read the same everywhere.
- The stop is a clean return, so the meetings already analysed are kept and the step exits 0.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `budget_stop_reason` passes no estimate (0), so the last meeting can overshoot the limit by one call's cost; the
  launcher and Jev screen accept the same overshoot for interactive calls.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Refs #3031` |
| Conventional Commits | yes | |
| New Python in packages/ | yes | |
| Docs | yes | `llm-spending-budget.md` |
| Telemetry and logging | yes | loguru |
| Tests | yes | 4 new tests fail before the change |
| Shared libraries | yes | full `packages/llm` suite and the root tests that import the module |
| GPU and paid compute | yes | starts no paid run; only refuses one |

## Test Coverage
`pytest packages/llm/tests` 1063 passed; three root test files 31 passed; ruff clean on the tests.

## Verdict
approve; merge when the required checks are green.
