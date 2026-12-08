---
pr: 2290
branch: feat/2285-homeless-resources
title: "feat(shelters): homeless shelters, food pantries and health centers with service tags"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(shelters): homeless shelters, food pantries and health centers with service tags

## Summary
This PR adds two loaders in `packages/ingestion/src/ingestion/shelters/`. One sweeps HomelessShelterDirectory.org's
listings JSON by id and keeps an allowlist of organization fields. The other loads HRSA's health center sites CSV.
dbt then builds two staging models and a gold mart, `homeless_resource`, with shelter, food pantry, women, pets,
health care and transitional housing tags and point-in-polygon placement. The first review pass found four
important issues: dry runs corrupted the resume state, a bad date could crash staging, a nameless HRSA row could
break the contract, and domestic violence shelter locations were published. All four are fixed in `565fb0be`, along
with the minor retry, email and coordinate findings. The models build and test clean (27/27). The remaining nits are
tag precision and cosmetics, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 11 (+1371 / -0), excluding this review
- Areas touched: packages, dbt_project, web_docs
- Commits:
  - 4d0aa4ca feat(shelters): homeless shelters, food pantries and health centers with service tags (#2285)
  - d89039cf docs(pr-2290): auto-write rubric review [skip review]
  - 565fb0be fix(shelters): withhold DV shelter locations, scrub emails, safe resume and date parsing (#2285)
- Range reviewed: `fb2df7f6..565fb0be`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass (on 4d0aa4ca) |
| Documentation Build | pass (on 4d0aa4ca) |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/` changed. Tags are false unless a source flag or the listing's own words support them.
- **Personal data:**
  - Clean after the fixes. The loader keeps `ALLOWED_FIELDS` only: the contact name, emails, enrichment blob, user id, session, IP and fax are dropped, and a test checks this.
  - Emails in free-text descriptions are removed in staging. 0 remain in the mart.
  - User reviews and Q&A are never fetched.
  - Domestic violence shelter address and coordinates are withheld (`location_withheld`): 174 directory rows and 16 HRSA sites, 0 coordinates published for them.
- **Scraping ethics:**
  - Clean. Requests are identified as `open-navigator`, slow (2 s), and stop on 403/429.
  - The home-line retry covers connection failures only, on a civic, non-Google host.
  - The site has no robots.txt and no terms. HUD Find Shelter (Google Places under HUD's key) and the bot-check pets site are deliberately not scraped.
- **Destructive data changes:** clean. New bronze tables are created by the loaders, and nothing is deleted.

## Strengths
- The personal-field allowlist plus a test listing the fields that must never pass is the right shape for a source that over-shares.
- It mirrors the reviewed DeFlock loader and `alpr_camera` placement, with an enforced contract, PK and FKs.
- The source and attribution are carried on every row, and the docs page says what is left out and why.

## Findings
### 🔴 Blocking (Critical)
None remaining.

### 🟡 Should fix (Important, non-blocking)
All fixed in `565fb0be`, and each one was verified:
- `directory.py`: dry runs wrote progress, and every run reset `next_id=1`, so an interrupted run could skip ids.
  - Fix: progress is saved only on real runs, and resets only at the end of the directory (`finish_progress`). Test added.
- `stg_shelter_directory__listing.sql`: `2020-02-31` passed the regex and crashed the cast.
  - Fix: `pg_input_is_valid`. The earlier `0000-00-00` crash was seen on the first local build.
- `stg_hrsa__health_center_site.sql`: a blank `Site Name` would violate the mart's NOT NULL.
  - Fix: filtered in staging.
- `homeless_resource.sql`: domestic violence shelter street addresses and points were published.
  - Fix: `location_withheld`, with address/lat/lon null and city, county and phone kept. Documented. Verified 0 leaks.

### 🔵 Nits / suggestions (Minor)
- `homeless_resource.sql`, `is_food_pantry` and `is_transitional_housing`: the text match on the description tags "referrals to the food bank" as a pantry. Flags cover most rows. Consider restricting the text match to the name, or to phrases like "provides a food pantry". Left as is.
- `directory.py` `bronze_rows`: a listing without a slug stores the site root as `source_url`. Cosmetic.
- `hrsa.py`: `with psycopg2.connect(...)` commits but doesn't close. Harmless in a one-shot CLI.
- Fixed in `565fb0be`:
  - The retry path raised a traceback on 403/429. It now exits cleanly.
  - HRSA 0,0 points are now null.
  - `&#039;` and `&rsquo;` are now decoded.
- Found while running: the site sends an empty 200 when one record in a 10-id chunk breaks its JSON encoder (ids 2081–2090). The loader now falls back to one id at a time and skips ids that stay empty. Test added.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2285 has all four parts; branch `feat/2285-homeless-resources`; `Closes #2285`; follow-ups #2288, #2289 |
| Conventional Commits | ✅ | Co-author trailers present |
| No fabricated data | ✅ | Tags are false unless supported |
| New Python in `packages/` | ✅ | `python -m ingestion.shelters.{directory,hrsa}` |
| dbt for transformations | ✅ | The loader only allowlists keys and lands raw JSONB; all typing and tagging is in dbt |
| Naming | ✅ | `state_code` + `state`, `website_url`, no dim/fact |
| Keys | ✅ | PK `resource_id`; FKs to `jurisdictions`. Not yet in `public` (#2289) |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `web_docs/docs/data-sources/homeless-resources.md`, kebab-case, frontmatter |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 10 unit tests: allowlist, parsing, chunking, empty-answer fallback, progress reset |
| Shared libraries | ✅ | New module only; `packages/ingestion` has no dependents on it |

## Test Coverage
- Unit tests: `pytest packages/ingestion/tests/test_shelters.py` passes 10 tests, and `ruff check` is clean.
- dbt: `dbt build --select stg_shelter_directory__listing stg_hrsa__health_center_site homeless_resource` gives PASS=27, ERROR=0. `dbt ls --select <models>+` shows no downstream models.
- Live data:
  - 18,391 HRSA sites loaded; 18,094 placed in a jurisdiction.
  - The directory sweep was in progress at review time (1,442 listings, 1,369 placed). It resumes on its own.
- Not run locally: the docs build. CI passed it.

## Verdict
approve-with-nits. The important findings are fixed and verified. The remaining nits are tag precision and
cosmetics, and none of them blocks the merge.
