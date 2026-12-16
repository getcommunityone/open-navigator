---
pr: 3837
branch: fix/3689-discovery-dead-quota-hosts
title: "feat(batch-jobs): show a running stage's pace and finish on its row"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-15
reviewer: cloud worker 3 (self-review against .claude/review-rubric.md)
verdict: approve
---

# PR Review: a running stage's pace and finish on its Batch jobs row (#3689)

## Summary
The collapsed stage row now shows `49/hr · done in ~28.5d` while the stage runs. It uses the same live seconds-per-file the expanded row already showed, moved into a tested helper. Display only. No API or data change, and no admin page moved (Batch jobs reads this machine's `data/cache` and warehouse, so it stays here under the #3473 exception). Approve.

## Scope of Change
- `web_app/src/lib/batchStagePace.ts` + test (new); `fmtEta` moved here unchanged.
- `web_app/src/pages/BatchJobStatusPage.tsx`: one span on the progress line, gated on `running`.
- `web_docs/docs/development/batch-jobs-stage-counts.md`: "The pace on the row".

## CI Status
Checked on the head commit before merge; see the PR's Checks tab.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The pace comes from the API's real stage timing; with no timing, nothing is shown.
- Personal data: none.
- Destructive changes: none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `stagePaceLabel` is computed twice per render in the JSX; it's trivial arithmetic, but a local const would read more cleanly.
