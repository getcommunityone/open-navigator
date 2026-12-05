---
pr: 1965
branch: fix/1665-fec-default-input-dir
title: "fix(fec): default contributions input dir resolves under the repo root"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 46e56bf22f8d3e1f61f8d7d9762844eb60246ff1
verdict: approve
---

# PR Review: fix(fec): default contributions input dir resolves under the repo root

## Summary

Automated review (#648) for PR #1965 on `fix/1665-fec-default-input-dir`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/fec/contributions.py`
- `packages/ingestion/tests/test_fec_contributions_pipeline.py`

## CI Status

See the PR checks on `46e56bf22f8d`.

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
