---
pr: 5163
issue: 2345
verdict: approve-with-nits
---

# PR #5163 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `perf/2345-lock-safe-schema-helper`, `Refs #2345` (one step of a larger issue, checklist in the issue); the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no personal data, no data changes (the helper only adds missing columns/indexes).
- **Correctness:**
  - Both helpers read the catalog first and run no DDL when nothing is missing, so a normal start-up takes no table lock.
  - On a lock timeout the transaction is rolled back (non-autocommit) before retry; other errors are re-raised. After 12 attempts it gives up without waiting.
  - `CREATE INDEX CONCURRENTLY` runs in autocommit, restored afterwards. An invalid index left by a cancelled concurrent build would count as existing; noted below.
- **Verification:** 5 unit tests on a fake cursor (no database touched) pass; ruff clean on the new module. The analyzer was not run end to end (needs paid model calls).
- **Docs:** `incremental-nightly-build.md` updated in the same PR.

No blocking findings.

## Nits
- `index_exists` could also check `pg_index.indisvalid` so a half-built concurrent index is rebuilt.
- Retry matching on the "lock timeout" message text could use `psycopg2.errors.LockNotAvailable` instead.
