---
pr: 5396
branch: feat/4172-rls-migration-128
title: "feat(security): row-level security on readers' own rows, migration 128 (#4172)"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(security): row-level security on readers' own rows, migration 128 (#4172)

## Summary
Implements step 4 of `web_docs/docs/development/admin-data-database-security.md` (`#4168`):
- Adds idempotent migration `packages/hosting/scripts/neon/migrations/128_row_level_security_own_rows.sql` enabling Postgres RLS on the 10 `public` account/settings tables (`social_follows` keyed on `follower_id`), the 4 user-owned `ops` request tables (`speaker_claim`, `person_claim`, `community_site_claim`, and `person_profile_edit` scoped via `ops.person_claim`), and the 2 anonymous insert-only `ops` request tables (`contact_submission`, `obituary_removal_request`).
- Uses `NULLIF(current_setting('app.user_id', true), '')::int` so unset or empty settings fail closed with 0 rows and no integer cast error.
- Adds `set_rls_user_id` (plus SQLAlchemy `after_begin` hook and `db.info.pop("rls_user_id", None)` on session close) and `asyncpg_user_transaction` in `api/database.py` (re-exported in `api/routes/search_postgres.py`).
- Updates `api/auth.py` `get_current_user` to validate `sub` as `int` and call `set_rls_user_id(db, user_id)` before querying `user`.
- Adds throwaway-Postgres tests (`tests/db/test_rls_migration_128_4172.py`) and updates the governed design doc.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `public.contact_oauth_state` (pre-login CSRF state) and `public.city_question_ask` (anonymous aggregate counts) have no `user_id` column and are documented as excluded from per-user RLS.
2. `api/routes/search_postgres.py` has 3 pre-existing unused-import (`F401`) warnings untouched by this PR; leaving them out keeps the diff focused.

## Verification
- `pytest -q tests/db/test_rls_migration_128_4172.py tests/db/test_ops_schema_migration_127_4170.py tests/test_admin_db_dependency_4171.py tests/test_api_oauth_and_contact.py tests/test_oauth_account_link.py` → `26 passed, 0 skipped`.
- `pytest -q tests/db/test_rls_migration_128_4172.py` (after test connection close cleanup and `from exc` chaining in `api/auth.py`) → `3 passed`.
- `ruff check --select F,E9 tests/db/test_rls_migration_128_4172.py api/database.py api/auth.py` → `All checks passed!`.
- `ruff check tests/db/test_rls_migration_128_4172.py` → `All checks passed!`.
- Not applied to Neon or production (step 5, `#4173`, is owner-only).

## Scans
- Secrets: clean.
- Privacy / personal data: clean (synthetic test fixtures only; strengthens reader row isolation).
- Fabricated data / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
