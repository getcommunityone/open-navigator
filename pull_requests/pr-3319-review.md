---
pr: 3319
branch: fix/369-municipal-generic-docstring
title: "fix(ingestion): municipal_generic stops claiming dbt reads its Parquet (#369)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: c9e51fdc95a694785d9564739062387a5db84e97
verdict: approve
---

# PR Review: fix(ingestion): municipal_generic stops claiming dbt reads its Parquet (#369)

## Summary

Automated review (#648) for PR #3319 on `fix/369-municipal-generic-docstring`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/municipal_generic.py`
- `packages/ingestion/tests/test_municipal_generic_369.py`

## CI Status

See the PR checks on `c9e51fdc95a6`.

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

## Coordinator review

- Checked: `data/bronze/municipal_meetings/` holds no files, and `load_to_bronze` has no caller outside its own `__main__`. The docstring path is the honest one of the two the issue allows. The module docstring names the tables to build when a real source arrives.
- 3 tests pass. Docstrings only, plus a new test file; no behaviour changes.
- verdict: approve
