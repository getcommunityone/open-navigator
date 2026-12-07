---
pr: 2396
branch: perf/2345-backup-drop-no-wait
title: "perf(dbt): removing a swap's backup never waits on a locked FK parent"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 5cdf1dfc35520abf17530193c57d9b520df9d795
verdict: approve
---

# PR Review: perf(dbt): removing a swap's backup never waits on a locked FK parent

## Summary

Automated review (#648) for PR #2396 on `perf/2345-backup-drop-no-wait`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/drop_backup_no_wait.sql`
- `tests/test_dbt_backup_drop_2345.py`
- `web_docs/docs/development/non-blocking-table-rebuilds.md`

## CI Status

See the PR checks on `5cdf1dfc3552`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
