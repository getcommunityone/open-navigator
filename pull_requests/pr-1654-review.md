---
pr: 1654
branch: fix/1653-postal-codes-bronze-schema
title: "fix(ingestion): postal_codes loader writes to bronze, not public"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: github-actions
head_sha: 3f9a6426e4522c6913319b810fb003d2ffc8e40a
verdict: approve
---

# PR Review: fix(ingestion): postal_codes loader writes to bronze, not public

## Summary

Automated review (#648) for PR #1654 on `fix/1653-postal-codes-bronze-schema`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/census/postal_codes.py`
- `packages/ingestion/tests/test_postal_codes_bronze_schema.py`

## CI Status

See the PR checks on `3f9a6426e452`.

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
