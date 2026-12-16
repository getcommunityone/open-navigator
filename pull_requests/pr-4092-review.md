---
pr: 4092
branch: feat/3031-nightly-step-cost
title: "feat(usage): print each step's meetings and cost for the nightly report"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session, cloud worker 2)
verdict: approve
---

# PR Review: each step's meetings and cost for the nightly report

## Summary
Adds `llm.usage.report --steps`: one row per batch step (launcher `step`, else prompt `stage`) and a `TOTAL` row with
calls, calls OK, failures, distinct meetings, unpriced calls and billed cost, read from the usage logs. `--by step` is a
new grouping for the ordinary report. Seven tests on made-up rows; the governed doc is updated. Refs #3031, not Closes:
the nightly skill change is the owner's.

## Scope of Change
- Files changed: 4
- Areas touched: packages (llm usage report, tests), web_docs
- Range reviewed: `origin/main..feat/3031-nightly-step-cost`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Unpriced calls add $0 and are counted separately; test rows stay in tests.
- Personal data: clean. Only step, stage and video IDs are read.
- Destructive: clean. Read-only over JSONL logs.

## Findings
- Blocking: none.
- Should fix: none.
- Nits: none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| New Python in packages/, not scripts/ | Yes | `llm.usage.report` |
| Issue, branch, Conventional Commit | Yes | #3031, `feat/3031-…` |
| Docs with the change | Yes | `llm-spending-budget.md` |
| No paid run | Yes | none |

## Test Coverage
`test_usage_report_steps_3031.py`: grouping, stage fallback, unpriced calls, total, since/until, JSON and table CLI.
`pytest packages/llm/tests` locally: 1126 passed, one unrelated failure from `yt_dlp` missing in the container.

## Verdict
approve
