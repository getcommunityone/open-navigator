---
pr: 4370
branch: fix/4351-drop-address-routes
title: "fix(api): stop serving parcel owner names and home addresses"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
verdict: approve
head_sha: 27616b96c
---

# PR Review: stop serving parcel owner names and home addresses

## Summary
`/api/addresses` and its four lookups read `bronze.bronze_addresses` and returned `owner_name`, and one route searched by that name. The site no longer calls them. The routes are unmounted and the module is deleted, so the OpenAPI schema has no address path and no `owner_name` or `owner_q`. Naming `bronze_addresses` on the hosted-copy command no longer copies it. The local bronze table is unchanged. Verdict is approve: this is the contract on #4351, and the new test would fail if a served schema offered an owner name.

## Scope of Change
- Files changed: 7 (+73 / -448, excluding generated `web_app/src/lib/api.types.ts`, which only loses the address routes)
- Areas touched: api / packages/hosting / web_docs
- Commits: 27616b96c fix(api): stop serving parcel owner names and home addresses
- Range reviewed: `main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not started at review |
| Documentation Build | not started at review |
| Backend Tests | not started at review |
| API Types | not started at review |

Local tests passed before the push. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The pre-commit secret scan passed. No database URL is printed.
- Fabricated data: clean. No figures are shown to a reader.
- Personal data: clean. The change removes a served path that would have returned homeowner names and home addresses. Tests use table names only. Bronze stays whole locally.
- Destructive data changes: clean. No table is dropped and no rows are deleted.

## Strengths
- The routes are deleted, not left mounted behind a flag.
- The hosted copy refuses the table even when it is named, which was the remaining way those names could be published.
- The OpenAPI test fails on `owner_name` or `owner_q` anywhere in the served schema.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/4351-drop-address-routes`; `Closes #4351`; the issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Yes | `fix(api): …` |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | The copy guard is in `packages/hosting`. No new `scripts/` file. |
| dbt for transformations | Yes | No SQL change |
| Naming | Yes | No new columns |
| Keys | Yes | No new public model |
| Calendar years | Yes | None |
| Scope label matches filter | Yes | No browse surface |
| Match evidence on filtered tiles | Yes | No search tile |
| Docs | Yes | `privacy-and-data-ethics.md` says parcel owner names are not served |
| Telemetry and logging | Yes | No new span. The copy refusal is a log line with table names only. |
| Tests | Yes | OpenAPI scan and the hosted-copy helper |
| Shared libraries | Yes | `packages/hosting` test for the new helper |

## Test Coverage
`test_the_api_has_no_address_route_and_names_no_owner` loads the served app and fails if any path starts with `/api/addresses` or the schema contains `owner_name` or `owner_q`. `test_naming_bronze_addresses_does_not_copy_it` checks a named copy. The response-cache tests still pass with the routes gone.

Run: `.venv/bin/pytest tests/test_api_addresses_removed_4351.py tests/test_response_cache_allowlist_3540.py tests/test_api_response_cache_2383.py packages/hosting/tests/test_sync_bronze_excludes_addresses_4351.py -q` — 34 passed.

Not run: a live copy to the hosted database. The helper is what `main` calls before it connects.

## Verdict
approve. Merge once Frontend Build, Documentation Build, Backend Tests, and API Types are green and the branch has no conflict.
