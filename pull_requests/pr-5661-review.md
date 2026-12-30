---
pr: 5661
branch: fix/5657-discover-finish-date
title: "fix(batch-jobs): the Discover finish date uses the 2,100 searches a day YouTube now allows"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 7fe62bea49d4afe3ce1842193561b897487e79e1
verdict: approve
---

# PR Review: fix(batch-jobs): the Discover finish date uses the 2,100 searches a day YouTube now allows

## Summary

Automated review (#648) for PR #5661 on `fix/5657-discover-finish-date`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/discover_eta.py`
- `api/routes/batch_jobs.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `tests/test_discover_eta_4593.py`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `7fe62bea49d4`.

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
