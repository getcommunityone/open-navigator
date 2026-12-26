---
pr: 5396
branch: feat/4172-rls-migration-128
title: "feat(security): row-level security on readers' own rows, migration 128 (#4172)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: ab966b1a5c6fe489ce5580a26287a96faf678ace
verdict: approve
---

# PR Review: feat(security): row-level security on readers' own rows, migration 128 (#4172)

## Summary

Automated review (#648) for PR #5396 on `feat/4172-rls-migration-128`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/auth.py`
- `api/database.py`
- `api/routes/search_postgres.py`
- `packages/hosting/scripts/neon/migrations/128_row_level_security_own_rows.sql`
- `tests/db/test_rls_migration_128_4172.py`
- `web_docs/docs/development/admin-data-database-security.md`

## CI Status

See the PR checks on `ab966b1a5c6f`.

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
