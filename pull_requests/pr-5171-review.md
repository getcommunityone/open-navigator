---
pr: 5171
branch: fix/5170-recent-45-days
title: "fix(discover): count a big city found with two meetings in the last 45 days"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 8058ef25d235ff6148345671bb45e9fc37208516
verdict: approve
---

# PR Review: fix(discover): count a big city found with two meetings in the last 45 days

Self-review by the agent that wrote the change.

## Summary

The recent-meetings window is 45 days, as the owner decided on 2026-12-23, and new channels load enough videos to show it.

## Scans

No secrets, no fabricated data, no personal data, no destructive data change.

## Checked

- The number lives in one constant; the page, the filter and the places Discover skips all read it.
- Loading 20 videos costs the same YouTube units as 5: a listing page holds 50.

## Findings

### 🔴 Blocking

None.

## Verdict

Approve.
