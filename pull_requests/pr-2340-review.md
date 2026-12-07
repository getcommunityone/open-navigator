---
pr: 2340
branch: fix/2339-loader-no-lock-on-start
title: "fix(openpublica): loader start takes no table lock when its columns already exist"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 0697702d920273ec4203a07ee996a9e3834a8835
verdict: approve
---

# PR Review: fix(openpublica): loader start takes no table lock when its columns already exist

## Summary

Automated review (#648) for PR #2340 on `fix/2339-loader-no-lock-on-start`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/openpublica/load.py`
- `packages/ingestion/tests/test_openpublica_pipeline.py`

## CI Status

See the PR checks on `0697702d9202`.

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
