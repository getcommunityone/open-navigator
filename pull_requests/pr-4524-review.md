---
pr: 4524
branch: docs/4487-nightly-serving-coverage
title: "docs(hosting): what the nightly build refreshes, and the seven tables it doesn't (#4487)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 0a4ed1472a13fa3cd935e46475af90b1dc2693ee
verdict: approve
---

# PR Review: what the nightly build refreshes (#4487)

## Summary

Answers #4487 with evidence: `dbt ls` shows the seven end tables and 45 of their inputs (52 models, all
`protected_after_drop`) are built by neither `nightly_safe` nor `tag:serving`, so `meeting_browse` and
`event_decision` stop moving; `public.meeting_browse` ends at 2026-12-08. The docs record the lists and the command to
repeat the check, and two lines that claimed the serving build refreshes every served table are corrected. The fix is
left to #4523, as the issue asks.

## Checks

- `dbt ls` counts reproduced from a clean worktree of main: 86 / 33 / 108, gap 52, all protected.
- Read-only warehouse query for the staleness figures.

## Rules

Docs only. No data, selector, privacy or neutrality change. The `.claude/commands/nightly-crawl.md` edit corrects a
factual line in a command file, not an agent rule.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### Nits

None.
