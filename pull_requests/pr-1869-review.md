---
pr: 1869
branch: fix/1627-safe-db-target-url
title: "fix(core-lib): stop DB writers from falling back to prod Neon when dev is unset"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: subagent (research) and coordinator
verdict: approve
---

# PR Review: fix(core-lib): stop DB writers from falling back to prod Neon when dev is unset

## Summary
Updates `core_lib.db.resolve_target_database_url(target="dev"|"prod")` so `"dev"` (the default) resolves only `OPEN_NAVIGATOR_DATABASE_URL` then `NEON_DATABASE_URL_DEV` and raises `RuntimeError` when neither is set — never silently falling back to production `NEON_DATABASE_URL`, `DATABASE_URL`, or a hardcoded localhost DSN. Adds `dsn_host()` for credential-free host logging, wires `--target {dev,prod}` across writer CLIs, and removes inline `NEON_DATABASE_URL` fallbacks across the YouTube and accessibility writers. Both blocking findings from the initial subagent review (`load_tiger_funcstat.run()` still using global `async_session()` instead of the resolved URL, and `accessibility` missing from CI `sys.path` in `test_target_url.py`) plus the should-fix items (`dsn_host()` hardening on libpq key=value DSNs, `--skip-load` in `batch_state_parcels.py`, `load_youtube_for_jurisdiction.py` prod fallback, and 7 unused `os` imports) have been fixed and verified. Verdict: **approve**.

## Scope of Change
- Files changed: 21 (+490 / -170, excluding review file)
- Areas touched: packages/core-lib / packages/scrapers / packages/ingestion / packages/hosting / packages/accessibility
- Range reviewed: `de4afa6c..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | Pass |
| Documentation Build (Docusaurus) | Pass |
| Backend Tests (Python) | Re-running on review-fix commit |
| API Types (OpenAPI -> TypeScript) | Pass |
| PR conventions (linked issue) | Pass |
| Write pull_requests/pr-N-review.md | Pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no real credentials, keys, tokens, or `.env` values added; `dsn_host()` hardened so neither URI credentials nor libpq key=value `password=`/`user=` tokens can leak into logs.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` are untouched.
- **Personal data / privacy & data ethics:** clean — no private personal data, sensitive traits, minors, or scraping-policy changes.
- **Destructive or bulky data changes:** clean — prevents accidental writes to production Neon; no `data/cache/` deletions or out-of-band warehouse mutations.

## Strengths
- Eliminates silent production Neon fall-through across `core_lib.db.resolve_target_database_url()` and all inline writer resolvers.
- Makes `load_youtube_events_to_postgres.py` and `materialize_bronze_jurisdictions_wikidata_tables.py` resolve DB URLs lazily in `main()`, preserving safe module imports in tests/CI.
- Explicit unit tests cover dev refusal when only `NEON_DATABASE_URL` is set, `--target prod` opt-in, `dsn_host` redaction for URI and libpq key=value strings, `load_tiger_funcstat.run()` target engine binding, and YouTube + accessibility writer loaders.

## Findings
### 🔴 Blocking (Critical)
- `packages/ingestion/src/ingestion/census/load_tiger_funcstat.py:97-101` (resolved): `run()` now creates its async engine/session directly from `resolve_target_database_url(target)` and disposes the engine in `finally:`, instead of calling global `async_session()`. Verified by `test_load_tiger_funcstat_uses_resolved_target_url`.
- `packages/core-lib/tests/test_target_url.py:108-131` (resolved): prepends `packages/accessibility/src` via `monkeypatch.syspath_prepend` so the test runs and passes in CI without `packages/accessibility` installed.

### 🟡 Should fix (Important, non-blocking)
- `packages/core-lib/src/core_lib/db/target_url.py:24-30` (resolved): `dsn_host()` now parses only `host`/`port`/`dbname` for libpq key=value strings and guards `parsed.port` against `ValueError`.
- `packages/scrapers/src/scrapers/parcels/batch_state_parcels.py:256-261` (resolved): skips DB URL resolution when `--skip-load` is set.
- `packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py:126-131` (resolved): switched to `resolve_target_database_url(args.target)` with `--target {dev,prod}` and `dsn_host` logging.

### 🔵 Nits / suggestions (Minor)
- Removed 7 newly unused `import os` statements (`ruff F401`) across touched writer files.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1627-safe-db-target-url`, PR closes #1627, issue has all four sections |
| Conventional Commits | Pass | Conventional commit subjects used |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | All changes in `packages/`; nothing added to `scripts/` |
| dbt for transformations | N/A | No SQL transformations added |
| Naming / Keys / Calendar years | N/A | No dbt models or API wire contracts changed |
| Scope label / Match evidence | N/A | No `web_app/` changes |
| Docs | Pass | Updated `packages/hosting/src/hosting/neon/README.md` and `packages/scrapers/src/scrapers/naco/README.md` |
| Telemetry and logging | Pass | Writer CLIs log `dsn_host(url)` via `loguru` (existing `accessibility` scripts keep `stderr`) |
| Tests | Pass | Regression tests in `packages/core-lib/tests/test_target_url.py` + dependent package suites |
| Shared libraries | Pass | Tested `core-lib`, `scrapers`, `hosting`, `ingestion` test suites (1,694+ passed) |

## Test Coverage
- Local `pytest packages/core-lib/tests/test_target_url.py -v`: 8 passed.
- Local `ruff check` on touched core-lib and updated files: passed.
- Full dependent suite (`packages/core-lib/tests`, `packages/scrapers/tests`, `packages/hosting/tests`, `packages/ingestion/tests`, `tests/test_core_lib_*`): 1,694 passed.

## Verdict
**approve** — ready to squash-merge once required CI checks are green on the latest commit.
