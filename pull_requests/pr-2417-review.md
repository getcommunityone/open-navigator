---
pr: 2417
branch: feat/2412-lakebase-publish
title: "feat(hosting): publish public to Lakebase, only what dbt rebuilt, with a shrink guard and keys kept (#2412)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude (coordinator review, replaces the heuristic bot file)
head_sha: 8a4219d15
verdict: approve-with-nits
---

# PR Review: #2417 publish public to Lakebase (#2412)

## Summary
Adds a Lakebase target, a daily mode driven by dbt's run_results.json, a shrink guard, and keeps keys and indexes through the table swap. It ships code only: it runs no publish, and production publishes still wait for the owner.

## Scans
- **Secrets:** none; env names only.
- **Fabricated data:** none in a served path. Test fixtures stay in tests.
- **Personal data:** none.
- **Destructive data changes:** the swap removes and replaces each served table, as it did before. New: a shrink refusal rolls back the whole transaction, so the staging table goes and the old table is untouched. The target connection is transactional (`lock_timeout` is committed before any copy), so that rollback is complete.

## Verified
- The restore order is primary/unique keys, then plain indexes (not ones backing a constraint), then foreign keys with `NOT VALID` added once. An incoming FK on another table is re-added on that table.
- A primary key the new rows break fails that object's transaction and leaves the old table. It is counted as failed, exit 1.
- `TARGET_INDEXES` uses `IF NOT EXISTS`, so an index already restored under the same name is skipped.
- The budget is skipped for `lakebase`; the Neon behaviour is unchanged.
- Checks: 27 hosting tests pass; all required checks are green.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
- The new code follows the module's `Optional`/`Dict` typing style, which ruff UP006/UP045 flag; the module had 22 such findings on main. A whole-module ruff cleanup is a separate change.
- The allow-list gap (38 unclassified public objects, including `meeting_headline`) predates this PR. It is logged as #2416.

## Verdict
**approve-with-nits**
