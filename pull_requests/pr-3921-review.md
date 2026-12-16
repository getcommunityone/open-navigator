---
pr: 3921
branch: feat/2754-community-site-page
title: "feat(api): hosted community site route and page for places with no website"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: read-only reviewer subagent and coordinator (cloud session), refining the github-actions heuristic review
verdict: approve-with-nits
---

# PR Review: feat(api): hosted community site route and page for places with no website

## Summary
This is the first slice of #2754: `GET /api/community-sites/{id}`, `GET /api/community-sites` and the page
`/community/:jurisdictionId`. Every section is built from existing `public` tables, the not-official banner comes
first, and each section has an explicit empty state. Nothing changes in dbt.

An independent reviewer checked every column the SQL reads against the dbt schema yml files and found them all
present. It raised one should-fix: a merged city-county's county row would have got a page although its government
has a website. It also raised two nits: a blank `website_url` was treated differently in SQL and in Python, and
`GoverningLink` had `state_code` without `state`. All three are fixed in 7facd01, with tests.

Verdict: approve-with-nits.

## Scope of Change
- Files changed: 10 (API route and tests, page, lib, page test, route, pageClose label, design page)
- Areas touched: api, web_app, web_docs
- Commits:
  - 430f5de feat(api): hosted community site route and page for places with no website
  - 7facd01 fix(api): leave merged city-county counties out of hosted community sites
  - e7e3cad docs(web_docs): record the first hosted community site slice and its follow-ups
- Range reviewed: `origin/main...feat/2754-community-site-page`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | Read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Test fixtures stay in tests; the served path returns only database rows, and empty lists render as empty states.
- Personal data: clean. Members come from `body_membership` and recent speakers from `body_recent_speaker` (roster officials only, as their schema says). No resident is returned.
- Destructive data changes: none.

## Strengths
- The rule is in one Python function and one SQL fragment, and a test checks that they agree.
- A community's meetings and members are always labelled with the governing body's name, never as the community's own.
- The page never says "official"; the banner and footer say it isn't.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None open. Fixed in 7facd01: `api/routes/community_sites.py` `eligibility()` now excludes `governing_basis = 'consolidated_city'`. Verified against `jurisdictions.sql` (consolidated-city rows), with a test.
### 🔵 Nits / suggestions (Minor)
1. `api/routes/community_sites.py` imports private names (`_BODIES_SQL`, `_MEMBERS_SQL`, `_SPEAKERS_SQL`) from `governing_bodies.py`. Sharing them keeps the two routes in step; renaming them public would be cleaner.
2. Not run against the warehouse: this session has no database. The column check was done against the schema yml files instead.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #2754`; branch `feat/2754-…`; contract added to the issue as a dated comment |
| Conventional Commits | Yes | Trailers present |
| No fabricated data | Yes | Explicit empty states |
| dbt for transformations | Yes | No transformation in Python; only a read filter |
| Naming | Yes | `state_code` and `state` together; `website_url` |
| Telemetry | Yes | OTel spans on both routes; loguru on errors |
| Docs | Yes | The design page is updated in the same PR |
| Tests | Yes | 23 API tests, 7 page tests |
| Privacy | Yes | Officials in their role only |

## Test Coverage
- The rule, including the merged city-county, blank-website, school-district, special-district and census-county-division cases.
- Community, government, unknown governing body, ineligible and 404 answers; the list with its state filter, and the empty list.
- The page: banner order, links, empty states, the government wording and an ineligible place.
- Run locally: pytest (61 across the touched route families), vitest, tsc, eslint and ruff, all clean.

## Verdict
approve-with-nits: merge once the required checks are green.
