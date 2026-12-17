---
pr: 4230
branch: feat/4204-your-town-pages
title: "feat(places): Your town gets a front page and tabs that are separate pages"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: the authoring agent (no separate reviewer)
head_sha: 61bf16854b4e2001abba9f2bd1138925c80ff20e
verdict: approve-with-nits
---

# PR Review: feat(places): Your town gets a front page and tabs that are separate pages

## Summary

A town gets a front page at `/jurisdiction/:id` and separate pages for Government, Community, Meetings, money and the
weekly paper. Meetings, votes and money are scoped by the place's id, not by part of its name. Old links keep working,
and tabs with no records are left out and logged. It also repairs the Government budget, which had been blank on the
home page since #3910. Nothing blocking was found. The author wrote this review, so it isn't an independent read.

## Scope of Change

- Files changed: 37 files changed, 2765 insertions(+), 819 deletions(-) (without generated files and this review)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - `3afcdca52` fix(places): keep a city's records off the page of a town with the same name
  - `e0373ee24` docs(pr-4230): auto-write rubric review [skip review]
  - `0769df3b4` test(api): tidy the place lookup test types
  - `9e465e8c6` feat(places): end each town page in one action and fold agendas by year
  - `65b00e155` feat(places): Your town gets a front page and tabs that are separate pages
- Range reviewed: `aac65a16b..61bf16854`

## CI Status

The first run failed Frontend Build: `town.test.tsx` loaded the PDF viewer, which needs `Promise.withResolvers`, missing
on CI's Node 20. The test now mocks the viewer, as two other tests do, and was re-run on Node 20. The PR's Checks tab has
the run for the latest commit; the four required checks must be green before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data: clean. Every figure comes from the API; a page with no records says so.
- Personal data and privacy: clean. Officials are shown with their official contact details only, and a signed-out
  reader's saved place is read from their own browser as before.
- Destructive or bulky data changes: none. No dbt change.

## Strengths

- A town that shares a city's name (Dunkirk, NY) doesn't show the city's officials, budget or nonprofits.
- What's New, Contested and Raised Eyebrows have one implementation, used by the home page and the town pages.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None open. "Public spending" counts denied and private projects; it is left off these pages and logged as #4217.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/components/PlacePaper.tsx` and its test are no longer used by any page and can be deleted.
- `web_app/src/components/DocumentViewerContext.tsx:10` imports the PDF viewer up front. Loading it when a document is
  opened would make every page that lists documents lighter.
- The money chart's labels are very small on a phone (390 wide).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4204; follow-ups #4217, #4219, #4221, #4223, #4225, #4226 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | API code only |
| dbt for transformations | Yes | Reads only, no new transformation |
| Naming | Yes | |
| Keys | n/a | No model changed |
| Calendar years | Yes | |
| Scope label matches filter | Yes | The frame, the page and the query use the same place id |
| Match evidence on filtered tiles | n/a | No new text filter |
| Docs | Yes | `web_docs/docs/development/your-town-pages.md` and eight edited pages |
| Telemetry and logging | Yes | |
| Tests | Yes | See the next section |
| Shared libraries | n/a | `packages/` untouched |

## Test Coverage

- API: `tests/test_api_places_4204.py` covers the lookup, the place filter on each route and the shared-name rule.
- Web: `src/pages/town/town.test.tsx` covers the frame, the tabs, the sections and each page's action.
- In a browser on real data, 1440 and 390 wide: Tuscaloosa and Tuscaloosa County; Abernant CCD at 1440 only. That was
  before the shared-name commit, which has API and unit tests but no browser check.
- Not run locally: the production web build and the docs build.

## Verdict

**approve-with-nits.** Merge when the required checks are green.
