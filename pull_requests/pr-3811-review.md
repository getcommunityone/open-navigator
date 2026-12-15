---
pr: 3811
branch: feat/3031-llm-budget-guard
title: "feat(llm): spending budget guard and month-to-date report"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): spending budget guard and month-to-date report

## Summary
Adds `llm.usage.budget`, which checks a paid model call against the limits in #3031:
- the daily budget, default 0;
- an optional per-step daily budget;
- the monthly total, default $200;
- the owner's monthly split per model.

Spend is read from the current month's usage logs. The PR also adds `llm.usage.report --month`. It's the first part of #3031 (`Refs`): no paid call path calls the guard yet, so nothing changes at run time. The guard matches the contract and is well tested. Approve with nits.

## Scope of Change
- Files changed: 4 (+804 / -0) plus this review
- Areas touched: packages (llm), web_docs
- Commits:
  - 0b40cfe feat(llm): spending budget guard and month-to-date report
  - 6d99883 fix(llm): budget guard covers suffixed model names, rejects non-finite limits
- Range reviewed: `a40d677..6d99883`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at time of writing |
| Documentation Build | pending |
| Backend Tests | pending (local `pytest packages/llm/tests` green) |
| API Types | pending (no API change) |

The merge waits for all four required checks to go green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The dollar defaults are the owner's stated limits (D9 and D10 on #3031), used as config and not shown as data. Unpriced calls are counted and flagged, never given a guessed cost.
- Personal data: clean.
- Destructive data changes: clean.

## Strengths
- The defaults fail closed:
  - the daily default of 0 blocks;
  - a malformed or non-finite env value keeps the default;
  - a negative value clamps to 0.
- Billed cost uses the same rules as `report._billed` and `record_llm_call`.
- Only the current month's log files are read, so a check stays cheap.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None left. Fixed in 6d99883, each with a test:
- Dated or suffixed model names (`claude-haiku-5-5-20261201`) skipped their per-model limit.
- `inf` and `nan` lifted limits.
- Times with a non-UTC offset landed on the wrong day.
- Unpriced calls passed silently. Every check now logs a warning, and the docs say to add the price.
### 🔵 Nits / suggestions (Minor)
- There is no reservation between check and call, so parallel workers can overshoot by about one batch. Revisit when the call paths are wired.
- `report --month` ignores `--since` and `--by`.
- The per-step override lets a step spend while the daily default is 0. The issue allows this, and the docs page now says so plainly.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3031-…`, `Refs #3031` (first part of a larger issue); the issue has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | Library module plus a `python -m llm.usage.budget` CLI; nothing in `scripts/` |
| dbt for transformations | n/a | |
| Docs | ✅ | New `web_docs/docs/development/llm-spending-budget.md` |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 24 new test cases |
| Shared libraries | ✅ | Full `packages/llm/tests` run locally, green. No dependent imports the new module yet |

## Test Coverage
- `packages/llm/tests/test_usage_budget_3031.py` covers:
  - daily 0 blocks;
  - within budget passes;
  - reaching the budget stops the run;
  - an estimate that would pass the limit is refused;
  - yesterday doesn't count against today;
  - the step override;
  - per-model defaults and env overrides;
  - the monthly total;
  - Jev versions share one line;
  - failed and unpriced calls;
  - bad and non-finite env values;
  - suffixed names;
  - UTC offsets;
  - only this month's files are read;
  - CLI exit codes and `--soft`;
  - `report --month --json`.
- Not run here: the guard against the owner's real usage logs.

## Verdict
approve-with-nits. Merge once the four required checks are green. Wiring the call paths, the spend endpoint and page, Jev pricing in dbt and the nightly summary stay on #3031.
