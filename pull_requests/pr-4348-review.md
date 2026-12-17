---
pr: 4348
branch: feat/4344-job-alerts
title: "feat(ops): alert the admin when a long job stalls, crashes or ends, or a disk is low"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator, with an independent read-only reviewer
verdict: approve
---

# PR Review: feat(ops): alert the admin when a long job stalls, crashes or ends, or a disk is low

## Summary

A timer-run check finds long jobs by the logs they hold open and sends one ntfy alert per change. Alerts hold the job or disk name and the state, never log text.

## Scope of Change

- Areas touched: packages/core-lib, web_docs
- Range reviewed: `origin/main..9fefc4890`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets, fabricated data, personal data, destructive data: clean

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

All found in review and fixed on the branch:
- A job stopped from the Batch jobs page was reported as a crash, because only a one-line exit file was understood.
- A job that passed one hour between its last two checks was never reported.
- A hung job that woke now and then could alert again and again.

### 🔵 Nits / suggestions (Minor)

- Fixed: the doc now says the timer needs WSL up and the user signed in.
- Known limit, in the doc: a job that keeps logging but gets nothing done isn't caught.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | filed under OPS-12.2 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| Docs with the change | yes | |

## Test Coverage

`test_job_watch_4344.py`: 19 passed, with a test for each fixed finding. Run live as a dry run and as a log-only timer.

## Verdict

**approve**: merge when required CI is green.
