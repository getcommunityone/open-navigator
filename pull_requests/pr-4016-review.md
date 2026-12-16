---
pr: 4016
branch: feat/2327-place-photo-mart
title: "feat(dbt): place_photo mart for the place page header photo"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve
---

# PR Review: feat(dbt): place_photo mart for the place page header photo

## Summary
Adds a staging view over the Commons photo bronze table and a contracted `place_photo` mart, one freely licensed,
credited photo per jurisdiction, published to `public` for the existing photo route. The compiled SQL behaves as
intended on fixture rows (banner preferred, non-free and school-district rows left out). ODCS contracts are
regenerated and checked. Approve with nits; merge waits on the owner's rebuild.

## Scope of Change
- Files changed: 8 ( 8 files changed, 377 insertions(+), 3 deletions(-))
- Areas touched: dbt_project, web_docs
- Commits: e971214b6 feat(dbt): place_photo mart for the place page header photo
- Range reviewed: `2edbf72d5..e971214b6`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | see the PR's checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean; a place with no file has no row. Personal data: the photo author is a
  Commons credit the licence requires, shown as Commons gives it; no private person is enriched. Destructive: clean.

## Strengths
- The free-licence rule matches the API's regex, so the mart and the route agree.
- PK, unique FK and accepted values are declared under an enforced contract.

## Second pass (2026-12-16, built on the warehouse)
- The loader saves each answer as it arrives, waits out a 429 that says how long, and later asks only about what is
  missing. One run read all 27,255 places in 1 h 40 min with no 429.
- `place_photo`: 20,566 rows (2,333 banners, 18,233 main images): 3,062 of 3,222 counties and 17,504 cities and towns.
  All 25 checks passed. 14 random rows and Northport, Tuscaloosa and Tuscaloosa County each had their own place's photo.
- Added: locator maps, flags, seals and documents are left out (`is_map_or_flag`, unit tested). Some towns had only a
  map where a photo should be.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The licence regex now lives in two places (SQL and Python); a test comparing them would keep them in step.
- `relationships` on `jurisdiction_id` is error severity; other public marts use warn. It can't fail here, since the
  mart inner-joins `jurisdictions`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Refs #2327` |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| dbt for transformations | yes | bronze → staging → mart |
| Naming | yes | `state_code` in staging; no dim/fact |
| Keys | yes | PK and FK declared and enforced |
| Docs | yes | data-source page updated |
| Tests | yes | schema tests; fixture run of the compiled SQL |

## Test Coverage
dbt parse/compile; compiled SQL on local Postgres fixtures; `models.odcs --check`; datamodels tests 38 passed.

## Verdict
approve-with-nits; hold for the owner's dbt rebuild.
