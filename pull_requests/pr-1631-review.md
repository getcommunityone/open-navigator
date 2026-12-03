---
pr: 1631
branch: fix/1630-loader-timestamptz
title: "fix(ingestion): parse ISO timestamps before binding to timestamptz"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: github-actions
head_sha: a5397c71b0b500069ee744a34bdcaddbbb1a1a24
verdict: approve
---

# PR Review: fix(ingestion): parse ISO timestamps before binding to timestamptz

## Summary

Automated review (#648) for PR #1631 on `fix/1630-loader-timestamptz`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/leagueofcities/directories.py`
- `packages/ingestion/src/ingestion/uscm/mayors.py`
- `packages/ingestion/tests/test_loader_timestamptz.py`

## CI Status

See the PR checks on `a5397c71b0b5`.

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
