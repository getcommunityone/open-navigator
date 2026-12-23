---
pr: 5169
branch: perf/2345-lock-safe-loaders-3
title: "perf(db): move the meeting and website lookup stores onto lock-safe ensure_columns (#2345)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-overnight
head_sha: 445c0fefb3f46ff453c5b1665a50305350a16705
verdict: approve
---

# PR Review: lock-safe columns for the lookup stores

## Summary
Removes the unconditional `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` from both lookup stores' DDL and adds the
columns through `core_lib.db.lock_safe.ensure_columns` (catalog read first, no lock when present). The DDL is
committed before the helper runs, so a lock-timeout rollback cannot undo CREATE TABLE.

## Scans
Secrets, fabricated data, personal data, destructive data changes: none. No dbt or data change.

## Verification
109 lookup and lock_safe tests pass; ruff clean. New tests check the DDL has no ADD COLUMN and the call order.

## Blocking
None.

## Nits
- website_lookup's `ensure_tables` ordering is covered only by the meeting_lookup test; same shape.
