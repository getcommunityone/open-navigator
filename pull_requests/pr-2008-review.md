---
pr: 2008
branch: fix/940-preserve-views-on-table-rebuild
title: "fix(dbt): preserve dependent public and dbt views across table rebuild swaps"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(dbt): preserve dependent public and dbt views across table rebuild swaps

## Summary

Fixes #940 by capturing and rebinding direct dependent regular views (`relkind = 'v'`) inside the dbt swap transaction in `postgres__rename_relation` (`dbt_project/macros/swap_guard.sql` + `dbt_project/macros/preserve_dependent_views.sql`), and by switching `publish_public_serving.sql` view updates to atomic `CREATE OR REPLACE VIEW` with an in-`DO`-block `DROP`+`CREATE` fallback only on `invalid_table_definition` (`42P16`). Because views are pre-locked outermost-first before Rename #1 and rebound in place via `CREATE OR REPLACE VIEW` immediately after Rename #2 before `COMMIT`, view OIDs stay intact and post-commit `DROP ... __dbt_backup CASCADE` drops zero compatible views — preventing mid-run "does not exist" API errors and preserving unselected dbt view models. All three non-blocking findings and minor nits from the initial rubric review were resolved and verified before final approval.

## Scope of Change

- Files changed: 5 (+625 / -20)
- Areas touched: dbt_project / web_docs / tests
- Range reviewed: `b2b3474a..HEAD` (including review follow-up hardening)

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean — no credentials, tokens, or connection strings added; `tests/test_dbt_preserve_views_940.py` reads local `OPEN_NAVIGATOR_DATABASE_URL` only.
- **Fabricated data:** clean — no served API/UI paths touched; doc metrics reflect real measured runs.
- **Personal data / Privacy & data ethics (#1080):** clean — PII-light `projections` in `publish_public_serving.sql` are untouched; no private person enrichment or sensitive attributes introduced.
- **Destructive / bulky data changes:** clean — no `data/cache/` deletions, large raw files, or warehouse DDL outside dbt macros and scratch-schema test fixtures.

## Strengths

- Hooks cleanly into existing `postgres__rename_relation` rather than forking dbt's `table` / `view` / `incremental` materializations, covering all three swap paths automatically without upgrade drift.
- Deadlock-aware pre-locking (`dep_depth DESC`) matches concurrent readers' `view -> base table` lock order across direct, transitive, and indirect diamond graphs, while propagating `lock_not_available` / `query_canceled` / `deadlock_detected` so `swap_guard` rolls back fast when blocked.
- Per-view PL/pgSQL subtransactions let breaking column changes degrade gracefully to `CASCADE` for only incompatible views while keeping compatible sibling views alive.
- Live concurrent-polling verification on `dbt run --select cpi_annual` recorded 5,996 reads with 0 errors and unchanged OIDs for both `public.cpi_annual` and `public.contact_official`.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (resolved in follow-up commit)
1. **Resolved — `dbt_project/macros/swap_guard.sql` (>51-char / >54-char identifier truncation):** Updated `is_backup_rename` and `is_swap_in_rename` to match dbt-postgres's `postgres__make_relation_with_suffix` truncation (`identifier[:max_len - 12] ~ '__dbt_backup'` and `identifier[:max_len - 9] ~ '__dbt_tmp'` using `from_relation.relation_max_name_length()`), with unit tests covering 54-char and 58-char identifiers.
2. **Resolved — `dbt_project/macros/preserve_dependent_views.sql` (`pg_depend` index & catalog OID filters):** Added `d.refclassid = 'pg_catalog.pg_class'::regclass` and `d.classid = 'pg_catalog.pg_rewrite'::regclass` so Postgres uses `pg_depend_reference_index` (~9x faster) and disambiguates catalog OIDs.
3. **Resolved — `dbt_project/macros/preserve_dependent_views.sql` (indirect diamond `dep_depth`):** Replaced the `direct`-only `edges` CTE with a walk over all regular-view edges reachable from `direct`, filtering `depths` back to `direct`, and added a live test verifying `v_indirect_diamond (2) > v_diamond (1) > v_stage (0)`.

### 🔵 Nits (resolved in follow-up commit)
- Restricted `tests/test_dbt_preserve_views_940.py` `_pg_connect()` to local `OPEN_NAVIGATOR_DATABASE_URL` (no `NEON_DATABASE_URL_DEV` fallback for scratch-schema DDL).
- Escaped underscores in `vn.nspname not like 'pg\_temp\_%' escape '\'`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/940-preserve-views-on-table-rebuild`; PR says `Closes #940`; #940 has Problem, Done when, Contract, Read first |
| Conventional Commits | Pass | Conventional Commit messages with `Co-authored-by` trailer |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | Only test file added under `tests/` |
| dbt for transformations | Pass | All logic in `dbt_project/macros/` |
| Keys / ODCS | Pass | `python -m models.odcs --check` valid |
| Docs | Pass | Updated `web_docs/docs/development/non-blocking-table-rebuilds.md` |
| Tests | Pass | Unit + live Postgres concurrent-reader tests in `tests/test_dbt_preserve_views_940.py` |

## Verdict

**`approve`** — All Done-When checks on #940 are met, all review findings and nits are resolved and verified locally against Postgres 16, and CI is ready to verify and merge.
