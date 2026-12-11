---
pr: 3148
branch: fix/2943-openpublica-links
title: "fix(api): remaining routes link Open Publica meetings to their own recording (#2943)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 9a7e22fd89c0f4bfc23a07bd2c2901445adf268a
verdict: approve
---

# PR Review: fix(api): remaining routes link Open Publica meetings to their own recording (#2943)

## Summary

Automated review (#648) for PR #3148 on `fix/2943-openpublica-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/provenance.py`
- `api/routes/chat_meetings.py`
- `api/routes/data_center_drill.py`
- `api/routes/data_centers.py`
- `api/routes/governing_bodies.py`
- `api/routes/read_review.py`
- `api/routes/search_postgres.py`
- `tests/test_api_data_center_drill.py`
- `tests/test_api_open_publica_links_2943.py`

## CI Status

See the PR checks on `9a7e22fd89c0`.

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
