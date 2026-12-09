---
pr: 2807
branch: feat/2789-wi-towns-ny-mayors
title: "feat(ingestion): Wisconsin town and New York city/village websites from their associations (#2789)"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 237277c30f8607b226afa7d60dc469f5260b8c40
verdict: approve
---

# PR Review: feat(ingestion): Wisconsin town and New York city/village websites from their associations (#2789)

## Summary

Automated review (#648) for PR #2807 on `feat/2789-wi-towns-ny-mayors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/leagueofcities/assoc_common.py`
- `packages/ingestion/src/ingestion/leagueofcities/directories.py`
- `packages/ingestion/src/ingestion/leagueofcities/nycom.py`
- `packages/ingestion/src/ingestion/leagueofcities/wisctowns.py`
- `packages/ingestion/tests/test_association_directories_2789.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `237277c30f86`.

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
