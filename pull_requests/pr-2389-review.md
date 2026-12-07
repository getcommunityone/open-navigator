---
pr: 2389
branch: fix/2387-openpublica-nan-json
title: "fix(openpublica): store NaN values in transcript responses as JSON null"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 2ea243d7639e9cc10beaf77ca0ffa23d297d8be5
verdict: approve
---

# PR Review: fix(openpublica): store NaN values in transcript responses as JSON null

## Summary

Automated review (#648) for PR #2389 on `fix/2387-openpublica-nan-json`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/openpublica/load.py`
- `packages/ingestion/tests/test_openpublica_pipeline.py`

## CI Status

See the PR checks on `2ea243d7639e`.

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
