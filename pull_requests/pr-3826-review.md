---
pr: 3826
branch: fix/3825-place-list-hangs
title: "fix(scrapers): list places from reduced channel rows so per-place YouTube steps start (#3825)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: a9c88b92c517e4f50c336c594f522dabe7a445b4
verdict: approve
---

# PR Review: fix(scrapers): list places from reduced channel rows so per-place YouTube steps start (#3825)

## Summary

Automated review (#648) for PR #3826 on `fix/3825-place-list-hangs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/catalog_channels.py`
- `packages/scrapers/tests/test_catalog_channel_fallback_2749.py`

## CI Status

See the PR checks on `a9c88b92c517`.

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
