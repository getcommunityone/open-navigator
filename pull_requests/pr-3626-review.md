---
pr: 3626
branch: fix/3588-public-reader-runtime-tables
title: "fix(hosting): stop public_reader from reading API runtime tables"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: d69e1f9aba63384339c5802978521d3642fe22a9
verdict: approve
---

# PR Review: fix(hosting): stop public_reader from reading API runtime tables

## Summary

Automated review (#648) for PR #3626 on `fix/3588-public-reader-runtime-tables`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/grant_public_reader_relation.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `tests/db/test_public_reader_no_personal_tables.py`
- `web_docs/docs/development/context-engineering.md`
- `web_docs/docs/development/read-only-database-role.md`

## CI Status

See the PR checks on `d69e1f9aba63`.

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
