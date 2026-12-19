---
pr: 4698
issue: 4171
verdict: approve-with-nits
---

# PR #4698 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/4171-admin-db-engine`, `Closes #4171`; the issue has all four parts.
- **Scans:** no secrets (the only URL is a placeholder in `.env.example`), no fabricated data, no personal data, no data changes.
- **Correctness:**
  - With `NEON_DATABASE_URL_ADMIN` unset, `get_admin_db` reuses the request's `get_db` session, so existing `dependency_overrides[get_db]` test fixtures still apply to admin routes (155 related tests pass).
  - With it set, a separate engine and session are used; `get_admin_db_pool` does the same for asyncpg.
  - The new test walks every route's dependency tree and fails if `get_admin_db` or `get_admin_db_pool` appears without `require_admin`.
- **Docs:** `admin-data-database-security.md` and `.env.example` updated.

No blocking findings.

## Nits
- `ruff` reports import-order and deprecated-import findings in `api/database.py` (some existed before) and an unused `noqa` in the new test.
- No route uses `get_admin_db_pool` yet; the `ops` tables move in #4170.
- The split-login path is untested against a real second login until the roles exist (#4173).
