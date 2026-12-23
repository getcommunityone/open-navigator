---
pr: 5173
branch: perf/2345-lock-safe-loaders-4
title: "perf(db): move council officials and analysis-cache loaders onto lock-safe ensure_columns (#2345)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-overnight (coordinator)
head_sha: 9e84664e9e82997b4d6ddca43574757e9d0c763f
verdict: approve
---

# PR Review: lock-safe columns for council officials and analysis-cache loaders

## Summary
Removes the unconditional `ADD COLUMN IF NOT EXISTS` from `load_council_officials` (DDL) and
`load_analysis_cache_to_bronze`, and adds the columns through `core_lib.db.lock_safe.ensure_columns`
(catalog read first, no lock when present). The council DDL is committed before the helper runs. Same pattern as #5165, #5167, #5169.

## Scope of Change
- 4 files, packages/ingestion, packages/llm, web_docs (doc list updated, about 21 loaders remain).
- Range reviewed: `origin/main..9e84664e9`

## Scans
Secrets, fabricated data, personal data, destructive data changes: clean. No dbt or data change.

## Verification
9 tests pass (new tests plus council-officials tests). `ruff check` on the new test file is clean; the 25 ruff
findings in the two touched source files are already on main and unchanged.

## Blocking
None.

## Nits
- The analysis-cache helper is tested through a stub only, not against a real connection (same as earlier slices).
