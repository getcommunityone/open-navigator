---
pr: 5092
branch: feat/4170-ops-schema-migration-127
title: "feat(security): migration 127 to move admin tables to ops schema (#4170)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 1c394a15aa392d77dd879c1804192eeb715de834
verdict: approve
---

# PR Review: feat(security): migration 127 to move admin tables to ops schema (#4170)

## Summary

Automated review (#648) for PR #5092 on `feat/4170-ops-schema-migration-127`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/scripts/neon/migrations/127_move_admin_tables_to_ops.sql`
- `tests/db/test_ops_schema_migration_127_4170.py`
- `web_docs/docs/development/admin-data-database-security.md`

## CI Status

See the PR checks on `1c394a15aa39`.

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
