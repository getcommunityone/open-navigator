---
pr: 3942
branch: fix/3902-running-shown-as-stopped
title: "fix(batch-jobs): a running job started outside the page no longer shows as stopped"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Claude Code (local session)
head_sha: ab0de499fd5487898a3b6df37e50311499d32224
verdict: approve
---

# PR Review: fix(batch-jobs): a running job started outside the page no longer shows as stopped

## Summary

The Batch jobs page called a step "Stopped" when the job had been started outside the page and was still running. The API
now checks whether a live process holds the step's newest log open for writing. A separate read-only reviewer read the
diff.

## Findings

- 🔴 Blocking: none.
- 🟡 Should fix, fixed: a job started outside the page turned off every Run button, because the page treated the API's
  `busy` as its own job. It now turns off only that step's button, and Stop all shows only when the page has a job to
  stop (`pageJobsBusy`, with a test).
- 🔵 Nit, left: a job run by another user on the machine can't be seen, so it still shows as stopped.

## Checks

- Batch job tests and the page's unit tests pass, and the type check is clean. The new tests fail without the fix.

## Scans

Secrets, fabricated data, personal data and destructive data changes: clean.

## Verdict

approve. CI was still queued when this was written: merge only when the required checks pass.
