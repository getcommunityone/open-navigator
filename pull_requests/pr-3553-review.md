---
pr: 3553
branch: fix/3385-fk-repoint-dbt-old
title: "fix(dbt): repoint foreign keys left on a __dbt_old copy of their parent (#3385)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 7ed1e09aaab715f1b067b4937509726163132af0
verdict: approve
---

# PR Review: fix(dbt): repoint foreign keys left on a __dbt_old copy of their parent (#3385)

## Summary

Automated review (#648) for PR #3553 on `fix/3385-fk-repoint-dbt-old`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/ensure_declared_foreign_keys.sql`
- `tests/test_ensure_declared_foreign_keys_783.py`
- `web_docs/docs/development/dbt-foreign-keys-cascade-drop.md`
- `web_docs/docs/development/non-blocking-table-rebuilds.md`

## CI Status

See the PR checks on `7ed1e09aaab7`.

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
