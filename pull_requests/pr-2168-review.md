---
pr: 2168
branch: fix/1246-positions-quotes-real-meetings
title: "fix(api): the home map's speaker quotes come only from real public meetings"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: d9631fa376bf8409eea6e09b77e1b0588fc59231
verdict: approve
---

# PR Review: fix(api): the home map's speaker quotes come only from real public meetings

## Summary

Automated review (#648) for PR #2168 on `fix/1246-positions-quotes-real-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `tests/db/test_positions_quotes_real_meetings_1246.py`
- `tests/test_api_data_center_positions.py`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `d9631fa376bf`.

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
