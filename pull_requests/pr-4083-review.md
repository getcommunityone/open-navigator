---
pr: 4083
branch: feat/4022-deadly-crashes-layer
title: "feat(map): deadly crash locations on the Traffic safety map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: read-only reviewer subagent (Sonnet) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(map): deadly crash locations on the Traffic safety map

## Summary
Adds a "Deadly crashes" locations layer to the Traffic safety map and story, from NHTSA's crash file: a staging model, the
mart `fatal_crash`, two API routes that group crashes in the database, and the map layer. It follows the health center
layer closely. The loader landed on main in #4078 while this branch was open; this branch dropped its own and reads
#4078's columns. The reviewer found nothing blocking. Two wrong doc statements were fixed. One nit stays open.

## Scope of Change
- Files changed: 34 (+1441 / -61, excluding `api.types.ts` and the generated contracts)
- Areas touched: api / web_app / web_docs / dbt_project
- Commits:
- `3b599929c` test(web_app): stub the cluster maps where no browser runs, so Leaflet can't fail the run (#4022)
- `2ffc11f4d` docs(map): say what bronze keeps of the crash file, and make the source link test exact (#4022)
- `4ee454409` docs(pr-4083): auto-write rubric review [skip review]
- `3b49ce9d4` fix(web_app): map layers ask for a box that always holds the whole screen (#4022)
- `ff30cc152` fix(web_app): tidy historical place names in the crash popup (#4022)
- `7ca65d410` docs(map): deadly crashes layer page, citation, contract and API types (#4022)
- `892f44378` feat(map): deadly crash locations on the Traffic safety map (#4022)
- Range reviewed: `3fec9aab3..91014a176`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | ✅ on `91014a176` |
| Frontend Build, first run | ❌ then fixed: all 3,208 tests passed, but a frame test already on main (#4032) loaded Leaflet with no browser. The three frame tests now stub the map; a probe counted 1 Leaflet load before and 0 after |
| PR conventions | ✅ |
| CodeQL | ✅ after a fix: it flagged a test's `startswith` on the NHTSA link; the test now compares the whole link |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. Every number comes from the served table. With no data the title falls back to a plain description and the map says none are mapped.
- **Personal data:** clean. One crash serves the road, city, county, month, year, deaths and whether someone outside a moving vehicle was involved. No age, sex, race, test result, injury, day or hour. A test fixes the list.
- **Destructive data changes:** none.

## Strengths
- Crashes are grouped in the database, so the browser never gets all 188,380.
- Wrong points are dropped by comparing the point's state with the state that reported the crash, and a dbt test guards it.
- The title counts only mapped crashes, and the info button says what is left out.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed.** The docs said alcohol results are never stored and that hospital times are never opened. Bronze keeps every column of `accident.csv`, which includes hospital times and, for 2020, `DRUNK_DR` (checked in bronze). Both pages now say so, and that none of it is served.
- **Not a defect.** "50 states and DC" against a possible Puerto Rico: no PR, GU or VI crash is in `public.fatal_crash`.
- **Not a defect.** A state missing a year would make "from 2020 to 2024" wrong for it: every state has all five years.

### 🔵 Nits / suggestions (Minor)
- `StoryStatesMap.tsx`, `HomeShapeMap.tsx`: on this layer the numbers card keeps its KPI rows (#2630), but not the meetings reading at its top, which repeats the headline. The survey, rules, health and camera layers do the same. Worth one change for all of them, not here.
- `clusterMapMath.ts`: rounding outward can widen the box by one extra 0.01 degrees. Harmless.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #4022, MAP-5.1; differences from its text are in a dated comment |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | No new package code; the loader is #4078's |
| dbt for transformations | ✅ | Bronze → staging → mart |
| Naming | ✅ | `state_code` and `state` both present |
| Keys | ✅ | PK `fatal_crash_id`; FK `county_jurisdiction_id` → `jurisdictions` |
| Calendar years | ✅ | Integer in the table, string in the API |
| Scope label matches filter | ✅ | The title names the state or the United States |
| Docs | ✅ | `deadly-crashes-layer.md`, `fatal-crash-layer.md`, `citations.md` |
| Telemetry and logging | ✅ | Spans on both routes |
| Tests | ✅ | Routes, page layer, map box rounding, dbt |

## Test Coverage
347 Python tests and 1,450 page tests passed locally, with `tsc` and the web build. `dbt build` of both models passed
(26 checks) before the merge with #4078; after it, the new query was run read-only and returned the same 188,380 rows with no
field changed. Looked at on screen: national, Georgia, street level, a crash's card, phone, the story page, and
Entertainment, where the layer doesn't show.

## Verdict
approve-with-nits
