---
pr: 5667
branch: feat/5666-brief-says-too-low
title: "feat(core-lib): the brief says when a pipeline stage produced far too little"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 0de02a1657e26fb47af1b28aac1e1e51f98ab365
verdict: approve
---

# PR 5667 review

## Summary
The phone brief now says when a pipeline stage produced far less than it should, and is loud about it once a day.

## Scope of Change
- `core_lib.notify.daily_brief`, its tests and `job-alerts.md`. It reads the same API answer as before and writes one date to `data/cache/ntfy_brief`.

## Checks
- Every number comes from the local API; a missing one is skipped, never read as zero.
- The message holds counts only: no log text, path, token or personal data.
- The minimums are fixed on purpose. An average of recent days would drop during a long failure and hide it.

## Findings
- Blocking: none.
- Nit: the new-video minimum (100) is low, because governments post little on weekends and holidays.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
