---
pr: 2681
branch: fix/2633-kpi-not-tracked-topics
title: "fix(home): cards for topics a source was never built for show not tracked, not 0"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: e3a5ca4786d09104c84189d517034166903a81e8
verdict: approve
---

# PR Review: fix(home): cards for topics a source was never built for show not tracked, not 0

## Summary

Automated review (#648) for PR #2681 on `fix/2633-kpi-not-tracked-topics`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_outcomes.py`
- `tests/test_api_topic_outcomes.py`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2633-not-tracked-topics.md`

## CI Status

See the PR checks on `e3a5ca4786d0`.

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
