---
pr: 5165
issue: 2345
verdict: approve-with-nits
---

# PR #5165 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `perf/2345-lock-safe-loaders`, `Refs #2345` (Step B, first slice; the issue stays open).
- **Scans:** no secrets, no fabricated data, no personal data, no destructive data change (only adds a missing column).
- **Correctness:**
  - `bmf_refresh` adds its column before the load transaction; the transaction's `lock_timeout` no longer covers a DDL.
  - `extract_votes` commits the `CREATE TABLE IF NOT EXISTS`, then calls `ensure_columns`, then upserts as before.
  - `load_pass2` runs the create in one transaction, the helper, then the upserts in a second; the helper commits per column.
- **Verification:** 47 tests pass (helper, bmf refresh, votes, pass2 label); ruff clean. Not run against a live warehouse.
- **Docs:** `incremental-nightly-build.md` lists the migrated loaders.

No blocking findings.

## Nits
- `load_pass2` loses single-transaction atomicity between table creation and upserts; harmless, both are idempotent.
