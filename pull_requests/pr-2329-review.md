---
pr: 2329
branch: feat/2309-feedam-hsds
title: "feat(shelters): add Feed America's open HSDS food directory to homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(shelters): add Feed America's open HSDS food directory to homeless_resource

## Summary
This PR adds a generic Open Referral HSDS 3.0 loader and lands Feed America's open U.S. food directory (CC BY 4.0) in
bronze. The gold mart `homeless_resource` gains about 156,000 in-scope food and benefit listings, with the credit Feed
America asks for. The PR also fixes the `shelter` tag for directory listings the directory files as shelters
(1,054 → 3,480). Approve.

## Scope of Change
- Files changed: 9, plus this review
- Areas touched: packages/ingestion, dbt_project, web_docs
- Commits:
  - 1837e4d5 feat(shelters): add Feed America's open HSDS food directory to homeless_resource (#2309)
  - the bot's review commit

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks on the head commit |
| Documentation Build | pass |
| Backend Tests | see PR checks on the head commit |
| API Types | see PR checks on the head commit |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The pre-commit secret hooks passed.
- **Fabricated data:** clean.
  - Every row comes from the feed.
  - `attribution` and `source_url` name Feed America.
  - No defaults or example numbers.
- **Personal data:** clean.
  - HSDS `contacts` (named staff) are never requested, and a test asserts it.
  - The services, locations, addresses and phones that are stored are organization records.
  - Nothing is served yet: there is no `public` view in this PR.
- **Destructive changes:** none. The new bronze table is created with `IF NOT EXISTS`, and loads are upserts.

## Strengths
- The loader follows the scraping rules:
  - It identifies as open-navigator.
  - It sends one request a second.
  - A 403 or 429 stops it, and a network failure is retried once.
  - Progress is saved, so it can resume.
- The staging model is a table, and the comment says why: as a view, the JSONB unpacking misled the planner, which
  then took a nested-loop plan for the mart's point-in-polygon.
- The scope is explicit:
  - School and summer meal sites are left out, because they are mostly schools.
  - FQHCs are left out, because they are already in from HRSA.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `source_url` is Feed America's home page, not a per-listing page. The feed has no public page per listing, so this
  is right for now. Revisit if one appears.
- A single HSD row has `resource_type = 'food_bank'`; the rest use `'foodbank'`. It is still tagged through its
  flags. Normalising it can wait.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2309, with all four parts. Branch `feat/2309-feedam-hsds`; the PR says `Closes #2309`. |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | `python -m ingestion.shelters.hsds` |
| dbt for transformations | ✅ | All joining and typing is in staging and the mart. |
| Naming / Keys | ✅ | Bronze PK (source, resource, record_id); a staging uniqueness test; mart PK and FKs unchanged. |
| Docs | ✅ | `homeless-resources.md` |
| Tests | ✅ | 6 new loader tests; the 11 existing ones still pass. |
| Privacy | ✅ | No contacts. Domestic violence rows are still withheld by the existing rule. |

## Test Coverage
- `pytest packages/ingestion/tests/test_shelters_hsds.py packages/ingestion/tests/test_shelters.py`: 17 passed.
- `ruff check` is clean.
- `dbt build --select stg_hsds__service_location homeless_resource`: PASS=23, ERROR=0. After the shelter-tag fix,
  PASS=19.
- The mart has 188,775 rows (feedam 156,153).

## Verdict
approve
