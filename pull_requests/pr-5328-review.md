---
pr: 5328
branch: fix/5271-census-place-trends-vintages
title: "fix(census): list only populated vintages in place_trends files"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 677372ad4aba678276c9ed607a7ac2947dc085f2
verdict: approve
---

# PR Review: fix(census): list only populated vintages in place_trends files

## Summary

Automated review (#648) for PR #5328 on `fix/5271-census-place-trends-vintages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/census/export_census_map_static.py`
- `packages/ingestion/tests/test_census_place_trends_5271.py`

## CI Status

See the PR checks on `677372ad4aba`.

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
