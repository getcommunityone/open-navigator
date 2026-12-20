---
pr: 5006
branch: feat/1323-dc-county-scope
title: "feat(api): data-center story endpoints accept a county scope (#1323)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(api): data-center story endpoints accept a county scope (#1323)

## Summary
The data-center story can now speak for a county. `jurisdiction_county` maps each government to one county, the listed endpoints and caption-facts accept `county_geoid`, and the page labels "Jefferson County, Alabama" and reads `?county=`. Tests cover the scope helper, SQL narrowing, and the step-up sentence. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 28 (+730 / -142) plus the URL follow-up
- Areas touched: api / dbt_project / packages / web_app / web_docs
- Commits:
  - a251d4310 feat(api): let data-center story endpoints accept a county scope
  - c3d5ef0b8 feat(web_app): honor ?county= on the data-center story
- Range reviewed: `7b54f1229..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending on latest commit at review time |
| Documentation Build | pending on latest commit at review time |
| Backend Tests | pending on latest commit at review time |
| API Types | pending on latest commit at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean
- Personal data: clean
- Destructive data changes: clean

## Strengths
- County narrowing uses the dbt mapping, not a Python name guess.
- Existing city and state scopes keep their previous filters.
- The step-up sentence now names the county the queries actually use.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- API `scope.county` is often null unless caption-facts looked the name up; the story label uses the county name from the client county step.
- `jurisdiction_county` was compiled, not rebuilt, on the shared warehouse.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #1323 |
| Conventional Commits | yes | |
| Scope label matches filter | yes | county label and `county_geoid` queries move together |
| dbt mapping | yes | `jurisdiction_county` |
| Docs | yes | data-stories.md |
| Tests | yes | API and frontend |

## Test Coverage
- pytest data-center + caption-facts + publish lists + odcs
- vitest scope, county, story, TopicStory
- tsc --noEmit
- dbt compile `jurisdiction_county`
- docs build

## Verdict
approve-with-nits
