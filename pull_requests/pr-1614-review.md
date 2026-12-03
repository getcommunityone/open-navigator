---
pr: 1614
branch: fix/1613-ingestion-env-and-cleanup
title: "fix(ingestion): resolve prod DB env vars, UTC timestamps, and dead scripts.discovery refs"
author: BlueHopper6
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review, supersedes the automated #648 pass)
head_sha: 9d74ea0e
verdict: approve-with-nits
---

# PR Review: fix(ingestion): resolve prod DB env vars, UTC timestamps, and dead scripts.discovery refs

## Summary

Closes #1613. The PR makes three changes:
- `sync_persons_to_bronze.py` resolves its target DB across four env vars with `postgres://` normalization.
- `wikidata_integration.py` fixes the docstring import path and switches 5 `datetime.utcnow()` calls to `datetime.now(timezone.utc)`.
- `create_nonprofits_gold_tables.py` removes the dead `scripts.discovery.irs_bmf_ingestion` import and keeps `discover_nonprofits_from_irs()` raising `RuntimeError` with `use_irs_data=False` guidance.

It adds offline tests in `tests/test_ingestion_env_and_cleanup.py`.

## Scope of Change

- `packages/ingestion/src/ingestion/openstates/sync_persons_to_bronze.py`
- `packages/ingestion/src/ingestion/publication/gold/create_nonprofits_gold_tables.py`
- `packages/scrapers/src/scrapers/wikidata/wikidata_integration.py`
- `tests/test_ingestion_env_and_cleanup.py`

## CI Status

All required checks green on `84af9329`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** the automated pass matched `postgres://u:p@db.example` and `postgresql://u:p@neon.example` in the new tests. These are dummy test inputs. **False positive.**
- **Fabricated / personal data:** none.
- **Destructive / production writes:** see 🔴 below.

## Strengths

- The wikidata timestamp and docstring fixes are correct and low risk.
- Dead-code removal in the gold creator is clean, and the error message still points callers to the working path.
- Tests are offline.

## Findings

### 🔴 Blocking (Critical)

- **A bronze writer can now fall through to production Neon.** `sync_persons_to_bronze` inserts into `bronze.bronze_jurisdiction_openstates`.
  - **Before:** it required `NEON_DATABASE_URL_DEV` and refused to run without it.
  - **After:** `_resolve_target_db_url()` falls back to `NEON_DATABASE_URL` and `DATABASE_URL` when `OPEN_NAVIGATOR_DATABASE_URL` and `NEON_DATABASE_URL_DEV` are unset. In this repo's `.env`, `NEON_DATABASE_URL` is the remote prod host (`NEON_DATABASE_URL_PROD` aliases it). The bronze rebuild plan (`web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`, safety rule 1) calls out exactly this fall-through as a prod-write hazard.
  - Project rule: migrations and loads target dev only (local 5433 / `NEON_DATABASE_URL_DEV`), never prod.
  - **Requested change:** limit the writer's chain to `OPEN_NAVIGATOR_DATABASE_URL` and `NEON_DATABASE_URL_DEV`, keep the "return 2 if unset" behaviour, and log the resolved target host (no credentials) before the first write. A test should assert that only `NEON_DATABASE_URL` set → exit code 2.

### 🟡 Should fix (Important)

None beyond the blocker.

### 🔵 Nit (Minor)

- The PR title says "resolve prod DB env vars". After the fix above it should read as dev/local resolution, so nobody reads it as permission to load prod.

## Update 2026-12-02: blocker fixed

At the owner's request, the agent pushed a follow-up commit to this branch:
- `sync_persons_to_bronze` now resolves only `OPEN_NAVIGATOR_DATABASE_URL` / `NEON_DATABASE_URL_DEV`, exits 2 otherwise, and logs the target host without credentials before connecting.
- Tests updated: `test_sync_persons_main_refuses_prod_neon_only` asserts exit 2 and no connection when only `NEON_DATABASE_URL` is set; a new test checks the host log omits the password.
- 7/7 tests in `tests/test_ingestion_env_and_cleanup.py` pass locally against the branch code.

Note: the same agent wrote the fix and this review. The repo-wide fall-through in `core_lib.db.resolve_target_database_url` and four YouTube loaders is tracked separately in #1627. There are two pre-existing ruff findings in the touched files (unused `sys` import, test import order), unchanged by this PR.

## Verdict

**approve-with-nits**
