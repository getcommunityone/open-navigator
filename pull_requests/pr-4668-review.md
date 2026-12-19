---
pr: 4668
branch: fix/4660-place-same-named-cities
title: "fix(meetings): place same-named city and town meetings on the government"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: data-dbt-specialist (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(meetings): place same-named city and town meetings on the government

## Summary
`int_recorded_meeting` now places a city, town, municipality, or blank-type meeting on the one government city or town of that name, uses the city when both are governments, and maps consolidated names through `consolidated_government_alias`. Unique catalog, Open Publica, typed, and unique-name matches still run first, so a meeting that already had an ID keeps it. The school-district guard holds: 481 New Brunswick transcripts typed `school_district` stay off `new_brunswick_3451210`. The first version of that regression check read the served type, which becomes `city` after a match, so it could not fail; the follow-up commit reads the transcript type and also checks Norwalk. Verdict is approve-with-nits: the remaining notes are pre-existing or operational, and required CI still has to finish on the latest commit.

## Scope of Change
- Files changed: 6 (+225 / -6, excluding the auto-written review file)
- Areas touched: dbt_project / web_docs
- Commits:
  - bd037d3e8 fix(meetings): place same-named city and town meetings on the government
  - ccbef86af Merge remote-tracking branch 'origin/main' into fix/4660-place-same-named-cities
  - d7fa62f83 docs(pr-4668): auto-write rubric review [skip review]
  - 59d41a9aa test(meetings): check school-district placement from the transcript type
  - 00ee27ab5 Merge remote-tracking branch 'origin/main' into fix/4660-place-same-named-cities
- Range reviewed: `3fcd79b90..00ee27ab5`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending on `00ee27ab5` |
| Documentation Build (Docusaurus) | pending on `00ee27ab5` |
| Backend Tests (Python) | pending on `00ee27ab5` |
| API Types (OpenAPI -> TypeScript) | pending on `00ee27ab5` |
| PR conventions | pending on `00ee27ab5` |

Previous head `ccbef86af` had Frontend Build, Documentation Build, and API Types green. Local `npm run build` in `web_docs` succeeded. Local `dbt test --select assert_recorded_meeting_places_same_named_cities_4660` passed after the test fix.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. Diff has no keys, tokens, cookies, or `.env` content.
- **Fabricated data in a served path:** clean. No UI or API numbers. Placement counts in the PR body are warehouse measurements.
- **Personal data / Privacy and data ethics:** clean. Meeting place IDs only.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean. New seed is 11 rows. No `data/cache/` change.

## Strengths
- Unique matches stay ahead of the new joins, so already-placed meetings keep their ID.
- Placement follows `is_government`: Deerfield, MA takes the town (`deerfield_2501116670`); Boston, MA takes the city (`boston_2507000`); Norwalk, CT takes the city (`norwalk_0955990`) because both rows are governments.
- School-district and county types skip the new joins. Warehouse check: 481 New Brunswick 2025-on transcripts typed `school_district`, 0 of them on the city.
- All 11 seed `jurisdiction_id` values exist on government rows in `public.jurisdictions`. None of the seed names equals a current `jurisdictions.name`, so they do not shadow `named_place`.
- `trend-measures.md` and `_intermediate.yml` record the placement order and the need to rebuild `recorded_meeting_year`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None remaining. The vacuous school-district check in the first commit was fixed in `59d41a9aa`.

### 🔵 Nits / suggestions (Minor)
- `int_recorded_meeting.sql` YouTube-only leg still has no `named_typed_place` join. That gap predates this PR.
- The positive checks (`boston`, `columbus`, `new_brunswick_city`, `indianapolis`, `deerfield_town`, `norwalk_city`) fail only when zero matching meetings are placed. They would not catch a partial miss. The school-district check is the one that fails on a wrong placement.
- Downstream of `int_recorded_meeting` includes `topic_meeting`, `recorded_meeting_county`, and other marts (`dbt ls --select int_recorded_meeting+`). This PR rebuilt `int_recorded_meeting` and `recorded_meeting_year`. Other dependents stay stale until a later build.
- Issue #4660 asked for 2025-on unplaced meetings to fall from 11,138 to about 2,600. After the rebuild the warehouse had 3,564 unplaced of 130,613, of which 2,675 had no place name. The PR reports the measured figure.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4660-place-same-named-cities`; PR says `Closes #4660`; issue has Problem, Done when, Contract, Read first. Placement follows the dated issue comment (government, not always the city). |
| Conventional Commits | yes | `fix(meetings):` and `test(meetings):` |
| No fabricated data | yes | |
| New Python in `packages/` | yes | No new `scripts/` files |
| dbt for transformations | yes | Placement is SQL in the intermediate model |
| Naming | yes | `state_code` kept; no `dim_`/`fact_` names |
| Keys | yes | Seed PK `(state_code, name)` and FK to `jurisdictions` in schema.yml. Seed lives in the seeds schema. |
| Calendar years | yes | No year columns added |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | `web_docs/docs/development/trend-measures.md` |
| Telemetry and logging | n/a | |
| Tests | yes | `assert_recorded_meeting_places_same_named_cities_4660` |
| Shared libraries | n/a | |

## Test Coverage
- Local: `dbt test --select assert_recorded_meeting_places_same_named_cities_4660` passed (Boston, Columbus, New Brunswick city, Indianapolis, school-district not on the city, Deerfield town, Norwalk city).
- Local: `web_docs` `npm run build` succeeded.
- `dbt ls --select int_recorded_meeting+` listed the downstream models named above.
- CI on `00ee27ab5` was still running at review time.

## Verdict
**approve-with-nits.** Merge when the required checks are green on the latest commit and the branch is mergeable.
