---
pr: 3163
branch: feat/3112-survey-map-option
title: "feat(maps): Survey option on the topic map Compare menu (CDC PLACES by county, Census Pulse by state)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: read-only reviewer subagent (general-purpose, Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(maps): Survey option on the topic map Compare menu (CDC PLACES by county, Census Pulse by state)

## Summary
The PR adds a Survey choice to the topic maps' Compare menu, built from free, professionally run surveys. It covers
CDC PLACES uninsured adults by county for health care, and Census Household Pulse by state for jobs (lost work income)
and homelessness (renters behind on rent). The layers are loaders in `packages/ingestion`, dbt marts with PK and FK
constraints served in `public`, a new `GET /api/topics/{topic}/survey-map`, and a self-contained `SurveyMap` that
draws each measure at the finest level its source publishes.

It works. The live branch API and Vite were checked against the warehouse, and two served county values were checked
against CDC's file. Topics without a measure get no option, and nothing is filled in.

The review found one real display gap (Connecticut) and one latent duplication (PLACES release), both fixed on the
branch. It also found one product gap on the home page (reads mode), filed as #3166. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 35 (+1,983 / -24, excluding the generated ODCS/ODPS contracts and this review)
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits:
  - 2c4e66218 feat(api): survey-map endpoint for the topic map's Survey option (#3112)
  - 32e394f60 feat(ingestion): load CDC PLACES county and Census Household Pulse state tables into bronze (#3112)
  - 9bca2d38e feat(dbt): survey_measure and survey_area_estimate marts, staging and seed (#3112)
  - 75659a49e chore(dbt): ODCS contracts for survey_measure and survey_area_estimate (#3112)
  - e1a953f29 docs(development): survey layer page states the Household Pulse state-table gap as read (#3112)
  - df7393669 feat(web): Survey option on the topic map's Compare menu (#3112)
  - f6c468925 fix(web): survey map title in plain words, one national colour scale, data date under the map (#3112)
  - 98c4a33f5 chore(web): ignore local vitest json output (#3112)
  - 16b273133 fix(web): survey map explains Connecticut's planning-region gap; staging pins one PLACES release (#3112)
  - plus merges of `origin/main` (conflict in `topicMapProps.tsx` / `StoryStatesMap.tsx` with #3158 resolved) and
    the review bot's commit
- Range reviewed: `3e3565016..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass (on c02df865e) |
| Documentation Build (Docusaurus) | pass (on c02df865e) |
| Backend Tests (Python) | pending at time of writing; required before merge |
| API Types (OpenAPI -> TypeScript) | pending at time of writing; required before merge |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in added lines.
- **Fabricated data in a served path:** clean.
  - Every figure comes from `survey_area_estimate`.
  - Missing data shows a plain colour, a "no survey estimate" readout and legend entry, and a plain-description title.
  - Numbers appear only in test fixtures. The "95%" hit is the interval label, not data.
- **Personal data:** clean. These are area-level aggregates with no person-level fields.
- **Destructive or bulky data changes:** clean.
  - No deletions or table changes outside dbt.
  - Raw source files (3.6 MB) live in gitignored `data/cache/surveys/`, not in git.

## Strengths
- Survey shows only where a measure exists. An old `?compare=survey` link on another topic falls back to the default
  (`resolveCompare`, tested).
- One colour constant (`SURVEY_RAMP`) feeds both the fill and the legend. One national scale is used at every drill
  level, so a shade never changes when the reader drills in.
- The API returns `measure: null` with no areas rather than inventing anything, and `available: false` when the
  tables aren't published. It has OTel spans, loguru, and tests with a stub pool.
- The decision page records the sources, the terms quoted with read dates, why each measure was chosen, and the limits:
  experimental Pulse data, no share intervals, modelled PLACES estimates, the age of the 2024 state data, and
  Connecticut.
- The loaders identify as `open-navigator`, make one server-filtered request (PLACES) or one fetch per file (Pulse),
  and keep `source.json`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Survey isn't offered on the home page topic maps (reads mode).**
  - Where: `web_app/src/components/home/topicMapProps.tsx:91-95, 121`.
  - On the home cards, #3158's `reads.control` (a Question menu) replaces the Compare menu. Survey is reachable there
    only through `?compare=survey`.
  - Verified: `HomeTopicStoryCard.tsx:129` and `HomeDataStories.tsx:309` call `useQuestionReads`, and
    `useQuestionReads.tsx` builds no `CompareMenu`.
  - The story pages are not affected.
  - Filed as #3166 (action-item), to be done next.
- **Connecticut counties showed "no survey estimate" with no reason. Fixed in 16b273133.**
  - PLACES reports Connecticut's 9 planning regions (091xx). They match `jurisdictions` (9 county rows 09110–09190, all
    served), but the map's us-atlas v3 shapes are the 8 legacy counties (090xx).
  - The hover now uses the existing `CT_PLANNING_REGION_UNAVAILABLE_TEXT`, with a test, and the docs page explains it.

### 🔵 Nits / suggestions (Minor)
- **`stg_cdc_places_county.sql` didn't filter `release`. Fixed in 16b273133.**
  - A second release in bronze would have duplicated (measure, county) rows in the mart. Staging now keeps the latest
    release.
  - Rebuilt the view: 2,958 rows, `dbt test` PASS=18.
- **Every topic page fetches the national survey payload.**
  - Where: `web_app/src/hooks/useTopicReading.tsx`, the `surveyQ` query.
  - The same call answers "is there a measure", so health care pages load about 2,956 county rows even if Survey is
    never opened.
  - The 10-minute `staleTime` makes this acceptable. A light `has-measure` check could replace it later.
- **The seed hard-codes the access date.**
  - Where: `dbt_project/seeds/survey_measure_seed.csv`. `citation_text` hard-codes "accessed on December 10, 2026",
    while the mart carries `fetched_at`.
  - It's correct for this load. A future reload should update it, or the citation should be built from `fetched_at`.
- **Dropped after verification:** the reviewer flagged that the descriptive menu's "Meetings" writes `compare=public`.
  `DEFAULT_COMPARE` is `'public'` (`readingKey.ts:304`), so `writeCompare` removes the parameter, and "Meetings" is
  the default view.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3112-…`; `Closes #3112`; issue has all four parts plus dated owner lines; follow-ups #3117, #3128, #3129, #3136, #3137, #3166 |
| Conventional Commits | ✅ | Every commit typed and scoped, with a co-author trailer |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | `python -m ingestion.cdc.places`, `python -m ingestion.census.household_pulse`; nothing in `scripts/` |
| dbt for transformations | ✅ | Percentages and matching in dbt staging/marts; Python only fetches and lands bronze |
| Naming | ✅ | `state_code` and `state` both present; no `dim_`/`fact_` |
| Keys | ✅ | PK `measure_id`; PK (`measure_id`, `jurisdiction_id`); FKs to `survey_measure` and `jurisdictions`, enforced (checked in `pg_constraint`) |
| Calendar years | ✅ | Real dates are `date` columns, served as ISO strings; no bare-year numbers |
| Scope label matches filter | ✅ | "Survey: <measure> · <place>, by <level>" follows `?compare=survey` and the drilled state |
| Match evidence on filtered tiles | n/a | No filtered tiles |
| Docs | ✅ | `web_docs/docs/development/topic-map-survey-layer.md`, kebab-case, frontmatter |
| Telemetry and logging | ✅ | OTel span with `record_exception` in the route; loguru in the loaders |
| Tests | ✅ | API (4), loader parsers (7), SurveyMap/CompareMenu/readingKey; each would fail without the change |
| Shared libraries | ✅ | `packages/ingestion` tests for the new loaders; `packages/datamodels` ODCS/ODPS tests 38 passed |

## Test Coverage
- **Run locally:**
  - API and loader tests: 11 passed.
  - ODCS/ODPS tests: 38 passed.
  - `npx tsc --noEmit`: clean.
  - Full vitest after merging main: 2,389 passed, 0 failed. After the review fixes, `SurveyMap.test.tsx` passed 14.
  - `npm run build`: OK.
  - ruff: clean on all new Python.
  - dbt seed/run/test on the named models: PASS=22, then PASS=18 after the staging change.
  - `dbt ls --select <new models>+`: only these models and their tests downstream.
- **Live check:** the branch API on :8011 and Vite on :5181.
  - Health care, national: "Starr County, Texas … 43.5%".
  - Arkansas: "Sevier County … 20.5%", matching CDC's file (17.0–24.3).
  - Jobs, by state: "Nevada … 20.7%".
  - `traffic-safety`: `measure: null`.
- **Not covered:**
  - The docs site build locally (CI's Documentation Build passed).
  - The home page reads-mode path (#3166).

## Verdict
**approve-with-nits.**
- There are no blocking findings.
- The Connecticut gap and the release duplication are fixed on the branch.
- The home page reads-mode gap is #3166.
- Merge once Backend Tests and API Types are green on the latest commit.
