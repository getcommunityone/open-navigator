---
pr: 5987
issue: 5986
branch: perf/5986-event-place-geocoded
title: "perf(dbt): materialize event_place_geocoded as an indexed table (#5986)"
author: getcommunityone
reviewed_at: 2026-12-31
reviewer: antigravity (self-review; requires independent second-model or owner review before merge)
head_sha: 98e80a40c
verdict: approve-with-nits
---

# PR Review: perf(dbt): materialize event_place_geocoded as an indexed table (#5986)

## Summary
Releases `event_place_geocoded` from `protected_after_drop` (owner approved 2026-12-31), materializes `gold.event_place_geocoded` as an indexed table with btree indexes on `(latitude, longitude)`, `(place_id, analysis_id)`, and `(event_place_id, extracted_at)`, and prepends it to `nightly.HOME_MODELS` in `llm.mentions.referenced.nightly` so new `bronze.place_geocode_cache` rows are picked up nightly before `event_place_home` runs.

## Scope of Change
- 8 files changed (+50 / -20):
  - `dbt_project/models/marts/event_place_geocoded.sql`
  - `dbt_project/models/marts/_schema_event_place_geocoded.yml`
  - `dbt_project/dbt_project.yml`
  - `packages/llm/src/llm/mentions/referenced/nightly.py`
  - `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
  - `packages/llm/tests/test_meeting_places_5463.py`
  - `packages/ingestion/tests/test_home_address_tracts_5560.py`
  - `web_docs/docs/development/nightly-rebuild-guard.md`

## Verification
- Targeted tests (146 passed, 0 failed):
  - `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
  - `packages/llm/tests/test_meeting_places_5463.py` (including `test_the_geocoded_places_are_never_a_table_no_job_rebuilds_5947`)
  - `packages/ingestion/tests/test_home_address_tracts_5560.py` (including updated `test_no_stored_row_changes_and_nothing_served_holds_a_homes_address`: `2 passed in 6.35s`)
  - `tests/test_api_near_home_4216.py`
- Local Postgres:
  - `dbt build --select event_place_geocoded` via `hosting.dbt_guard`: `PASS=26 WARN=0 ERROR=0` (1 table model, 4 data tests, 21 project hooks, 248 public views republished).
  - `ANALYZE gold.event_place_geocoded` completed.
  - `gold.event_place_geocoded`: `relkind='r'`, `98,498` rows, PK + 3 valid/ready btree indexes (`(latitude, longitude)`, `(place_id, analysis_id)`, `(event_place_id, extracted_at)`).
  - `public.event_place_geocoded`: `relkind='v'`, `4,003` rows.
- Local benchmarks (temporary `:8099` server, stopped after checks):
  - `collect_around(all, 1.0mi)`: `46.1–66.6ms`; `collect_around(decision, 1.0mi)`: `48.9–60.1ms`.
  - `collect_around(all, 5.0mi)`: `85.8–108.7ms`; `collect_around(decision, 5.0mi)`: `71.2–103.6ms` (`EXPLAIN ANALYZE` `mile_sql[decision]`: `108.7ms`, down from `1,263.0ms`).
  - `POST /api/near-home` (`lat/lon`): `1,235.5ms` → `570.0ms` warm (remaining time is external U.S. Census Geocoder HTTP call, measured `623.1ms` standalone); `POST /api/near-home` (`zip: "35401"`): `30.6–67.0ms`.
- Lakebase dry-run: `sync_public_to_neon --target lakebase --only event_place_geocoded --dry-run` exited `0` (`1 object`, `~2.0 MB`).

## Findings
### 🔴 Blocking
None in self-review.

### 🟡 Should fix / Notes
- Follow-up: `POST /api/near-home` by `lat/lon` still spends ~623ms in the external U.S. Census Geocoder HTTP call (`census_point`). Outside this PR's scope.
- `dbt_project/dbt_project.yml` releases `event_place_geocoded` from `protected_after_drop` per owner approval on 2026-12-31; confirm in independent review.

## Privacy, Safety & Spending
- Public view `public.event_place_geocoded` continues applying the `served_event_place_geocoded()` PII-light projection (home addresses hidden, approximate tract/block area only).
- `test_no_stored_row_changes_and_nothing_served_holds_a_homes_address` confirms existing tables are untouched and no served table leaks a home address.
- No secrets, no paid runs, no destructive changes, no Lakebase publish or deploy executed.

## Verdict
`approve-with-nits` (self-review only). Do **not** merge until GitHub CI passes and an independent second-model or the owner reviews and approves.
