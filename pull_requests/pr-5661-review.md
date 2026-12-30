---
pr: 5661
branch: fix/5657-discover-finish-date
title: "fix(batch-jobs): the Discover finish date uses the 2,100 searches a day YouTube now allows"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 7c4986950a45e312a0482907b5b36d9452e77440
verdict: approve
---

# PR 5661 review

## Summary
The finish date on the Batch jobs page counts on the 2,100 searches a day YouTube now allows, not 200.

## Scope of Change
- One constant and its note, one log line, docs and tests.

## Checks
- 58,073 places left at 2,100 a day is 27.7 days; the new test holds that figure.
- The pace is still what was measured in the last 24 hours, so a slower day still shows a later date.
- Nothing reads the reworded log line (searched the repository and the local watcher).

## Findings
- Blocking: none.
- The limit ends on 2027-06-30; the comment next to the number says so (#2858).

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
