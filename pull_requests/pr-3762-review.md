---
pr: 3762
branch: perf/3637-home-meetings-recent
title: "perf(api): defer meeting_body_type join until after LIMIT in /api/meetings?sort=recent"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: b1a7ad2680a84b3f6df37f96695440b4f348b126
verdict: approve
---

# PR Review: perf(api): defer meeting_body_type join until after LIMIT in /api/meetings?sort=recent

## Summary

Automated review (#648) for PR #3762 on `perf/3637-home-meetings-recent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `tests/test_api_meetings_body_type.py`
- `web_docs/docs/development/postgres-serving-vs-batch.md`

## CI Status

See the PR checks on `b1a7ad2680a8`.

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
