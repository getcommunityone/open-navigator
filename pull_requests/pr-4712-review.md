---
pr: 4712
branch: feat/4442-jurisdiction-approval-limit
title: "feat(dbt): replace default 50k limit with sourced jurisdiction_approval_limit (#4442)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: df6de5fb33e0fe5c142c737855b33c65027a047b
verdict: approve
---

# PR Review: feat(dbt): replace default 50k limit with sourced jurisdiction_approval_limit (#4442)

## Summary

Automated review (#648) for PR #4712 on `feat/4442-jurisdiction-approval-limit`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/lenses.py`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_item_flags.yml`
- `dbt_project/models/marts/item_flags.sql`
- `dbt_project/seeds/_schema_jurisdiction_approval_limit.yml`
- `dbt_project/seeds/jurisdiction_approval_limit.csv`
- `tests/test_api_lenses_approval_limit_4442.py`
- `tests/test_api_lenses_neutral_4440.py`
- `web_docs/docs/development/code-walkthrough.md`

## CI Status

See the PR checks on `df6de5fb33e0`.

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
