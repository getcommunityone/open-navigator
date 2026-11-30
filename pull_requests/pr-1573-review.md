---
pr: 1573
branch: fix/1569-discover-stops-empty-log
title: "fix(batch-jobs): keep Discover running through VPN route flaps and never show an empty log"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 7844acdc1cf715b6bb5f0ba5b89a8d1d07aa19d8
verdict: approve
---

# PR Review: fix(batch-jobs): keep Discover running through VPN route flaps and never show an empty log

## Summary

Automated review (#648) for PR #1573 on `fix/1569-discover-stops-empty-log`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `packages/scrapers/src/scrapers/youtube/vpn_guard.py`
- `packages/scrapers/tests/test_youtube_vpn_guard.py`
- `tests/test_batch_job_launch_inactivity.py`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-analysis-light-full-design.md`

## CI Status

See the PR checks on `7844acdc1cf7`.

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
