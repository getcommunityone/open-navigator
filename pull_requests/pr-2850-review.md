---
pr: 2850
branch: feat/2822-meetings-body-filter
title: "feat(api): filter meetings by governing body and list a place's bodies"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: beaeb0d54369522bae7f2fa4ccfb7c3b5407322e
verdict: approve
---

# PR Review: feat(api): filter meetings by governing body and list a place's bodies

## Summary

Automated review (#648) for PR #2850 on `feat/2822-meetings-body-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_browse.py`
- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/test_api_meetings_body_type.py`
- `tests/test_api_search_meetings_body_type.py`

## CI Status

See the PR checks on `beaeb0d54369`.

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
