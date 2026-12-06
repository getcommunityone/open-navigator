---
pr: 2087
branch: feat/1593-discover-municipalities
title: "feat(scrapers): search municipalities as well as counties in Discover"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(scrapers): search municipalities as well as counties in Discover

## Summary

This PR extends the Discover step (`load_missing_county_channels.py`) to search municipalities alongside counties so the Discover progress bar (which already counts both scraped tables) can advance on municipalities (#1593). It adds `--entities counties,municipalities` (default both), parameterizes `missing_jurisdictions_sql()` / `fetch_missing_jurisdictions()` via an allow-listed entity map while preserving `missing_counties_sql()` / `fetch_missing_counties()` wrappers, extends `stamp_channel_checked(conn, *, state_code, geoid, entity="counties")` to stamp `bronze.bronze_jurisdictions_municipalities_scraped`, dispatches `city_name` vs `county_name` to `YouTubeChannelDiscovery.discover_channels()`, carries `jurisdiction_type` through the candidate CSV into `load_channel_candidates_to_catalog.py`, adds unit tests, and removes the "Not covered yet" section from `web_docs/docs/development/batch-jobs-discover.md`.

All contract items and "Done when" criteria in #1593 are satisfied cleanly, SQL identifiers are strictly allow-listed, backward compatibility with existing callers/tests is preserved, and the three reviewer nits were addressed in a follow-up polish commit. Verdict is **approve**.

## Scope of Change

- Files changed: 6 (+484 / -55, excluding `pull_requests/pr-2087-review.md`)
- Areas touched: `packages` (`scrapers`), `web_docs`
- Commits:
  - `4b6e3d9d` feat(scrapers): search municipalities as well as counties in Discover
  - follow-up polish commit addressing reviewer nits + verified review file (`[skip review]`)

## CI Status

All initial checks on `4b6e3d9d` (`PR conventions`, `Documentation Build`, `Frontend Build`, `API Types`, `Detect Docker-relevant changes`) passed before the polish push; re-running full CI on the final head commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean — no API keys, passwords, tokens, credentialed URLs, `.env` values, or cookie files in the diff.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` are untouched; synthetic channel/jurisdiction fixtures exist only inside `packages/scrapers/tests/`.
- **Personal data & privacy/data ethics (`AGENTS.md`, #1080):** clean — operates strictly on public municipal/county government jurisdictions and official public meeting channels via `YouTubeChannelDiscovery` with existing VPN guard and rate-limiting unchanged.
- **Destructive or bulky data changes:** clean — no deletions under `data/cache/`, no bulky files committed. Only `channel_checked_at` progress timestamps on existing bronze scraped tables are updated.

## Strengths

- **SQL injection safety via strict allow-lists:** Both `discover_progress.ENTITY_TABLES` and `load_missing_county_channels._ENTITY_SPEC` map validated entity keys to constant table names and `jurisdiction_type` literals (`'county'` / `'municipality'`), raising `ValueError` on unknown values before any SQL executes.
- **Exact parity with `int_jurisdictions`, scraped tables, and `YouTubeChannelDiscovery`:** `int_jurisdictions` emits `jurisdiction_type = 'municipality'`, `bronze.bronze_jurisdictions_municipalities_scraped` has matching scraped/progress columns, and `YouTubeChannelDiscovery.discover_channels()` uses `"county" if (county_name and not city_name) else "municipality"`, matching the `city_name` vs `county_name` dispatch.
- **Backward compatibility preserved:** `missing_counties_sql()`, `fetch_missing_counties()`, `stamp_channel_checked(..., entity="counties")`, `county_name` CSV key, and `load_channel_candidates_to_catalog.py --jurisdiction-type` fallback keep existing callers working without breaking changes.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor — all addressed)

1. **`load_channel_candidates_to_catalog.py:69`** — Fixed whitespace-only `jurisdiction_type` fallback to strip before `or`, and documented `jurisdiction_type (optional)` in the module docstring.
2. **`load_missing_county_channels.py:2,267`** — Generalized county-only module and `discover_channels()` docstrings to cover counties and municipalities.
3. **`test_load_missing_county_channels_selection.py`** — Added unit tests for single-entity `entities=("municipalities",)` default `--jurisdiction-type` forwarding and whitespace/missing `jurisdiction_type` CSV fallback.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1593-discover-municipalities`, `Closes #1593`, issue #1593 has all 4 sections |
| Conventional Commits | Yes | Conventional commit subjects with `Co-authored-by:` trailer |
| No fabricated data | Yes | Clean scan |
| New Python in `packages/` | Yes | All Python changes in `packages/scrapers/` |
| dbt for transformations | Yes | Reads existing intermediate & bronze progress tables; no transformation logic added |
| Naming | Yes | Consistent `state_code`, `website_url`, `jurisdiction_type`, `geoid` |
| Keys | n/a | No `public` dbt models modified |
| Calendar years | n/a | No calendar year columns touched |
| Scope label matches filter | n/a | No frontend/API scope changes |
| Match evidence on filtered tiles | n/a | No tile UI changes |
| Docs | Yes | `web_docs/docs/development/batch-jobs-discover.md` updated in same PR; "Not covered yet" removed |
| Telemetry and logging | Yes | Uses `loguru` with `install_log_redaction()` intact |
| Tests | Yes | Unit tests cover progress stamping, entity parsing, municipality SQL, `city_name` dispatch, mixed + single-entity runs, and catalog fallback |
| Shared libraries | Yes | Dependent scraper and batch-job suites verified locally |

## Test Coverage

- Verified locally via `pytest` across `packages/scrapers/tests/` and dependent suites (`test_discover_progress.py`, `test_load_missing_county_channels_selection.py`, `test_target_url.py`, `test_batch_job_*`).

## Verdict

**approve** — All contract items and "Done when" criteria in #1593 are met and all reviewer nits are resolved. Ready to squash-merge once CI is green on the final commit.
