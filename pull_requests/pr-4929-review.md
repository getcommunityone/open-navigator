---
pr: 4929
branch: fix/4926-dropout-duplicate-start
title: "fix(llm): dropout check no longer crashes when two caption segments share a start time"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (one-line change; no subagent)
verdict: approve
---

# PR Review: fix(llm): dropout check no longer crashes when two caption segments share a start time

## Summary
`reference_intervals` sorted `(start, segment_dict)` tuples. When two caption segments shared a start, `sorted()`
compared the dicts and raised `TypeError`, before any Gemini request. The meeting then failed every try in the daily
free-key run (`dqZpkFspp8Y`, 2026-12-20). The fix sorts on the start alone. A regression test fails on the old code and
passes on the new, and the offline repro on the real meeting now returns its reference intervals. Approve.

## Scope of Change
- Files changed: 2 (+17 / -3)
- Areas touched: packages (llm)
- Commits: 1925ff33c fix(llm): dropout check no longer crashes when two caption segments share a start time
- Range reviewed: `9c1136bee..1925ff33c`

## CI Status
| Check | Status |
|---|---|
| Required checks | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean on all four. No served path, no data change, no credentials.

## Strengths
- The smallest fix that removes the crash. Output order for distinct starts is unchanged, and segments that share a
  start keep their input order (stable sort).
- The test names the issue and reproduces the exact failure.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None. Both files were already unformatted on `main` (checked with `ruff format --check` on the `main` copies); leaving
them unformatted keeps this diff to the fix.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4926-...`; `Closes #4926`; issue has all four parts, filed in Jira (SCRUM-2912) |
| Conventional Commits | Yes | With co-author trailer |
| New Python in `packages/` | Yes | Change in `packages/llm` |
| Tests | Yes | Regression test fails before the fix |
| Shared libraries | Yes | gemini tests, `test_free_daily_3973.py`, `test_audio_extract_failures_3412.py`: 523 passed |
| Others | n/a | No dbt, API, UI or docs behaviour change |

## Test Coverage
`test_reference_intervals_segments_sharing_a_start_dont_raise` (new). 523 tests passed locally. Offline repro with the
network blocked: `dropout_reference("dqZpkFspp8Y")` returns 2,973 intervals.

## Verdict
approve. Merge when the required checks are green.
