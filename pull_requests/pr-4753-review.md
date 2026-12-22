---
pr: 4753
branch: feat/4751-dc-decisions-year-relevance
title: "feat(data-centers): add year and relevance filters to decisions endpoint (#4751)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 74a7241f19c4ec0f090376ea4f76b95448ff175a
verdict: approve
---

# PR Review: feat(data-centers): add year and relevance filters to decisions endpoint (#4751)

## Summary

Automated review (#648) for PR #4753 on `feat/4751-dc-decisions-year-relevance`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `tests/test_api_dc_decisions_filters_4751.py`
- `web_app/src/api/dataCenters.ts`

## CI Status

See the PR checks on `74a7241f19c4`.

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
