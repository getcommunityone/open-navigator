---
pr: 2331
branch: feat/2289-serve-homeless-resource
title: "feat(api): serve help near a place from homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(api): serve help near a place from homeless_resource

## Summary
This PR publishes `homeless_resource` to `public`, scoped by state like the other marts, with its ODCS contract. It
adds `GET /api/homeless-resources`, which searches by jurisdiction, by point and radius, or by state, with tag
filters. The privacy handling is right:
- A domestic violence shelter never comes back with an address, coordinates or a distance.
- The caller's coordinates are not stored, logged or traced.
- An empty answer points to 211, and nothing is invented.

Approve.

## Scope of Change
- Files changed: 8, plus this review
- Areas touched: api, tests, dbt_project (macro, contracts), web_docs

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| API Types | pass |
| Documentation Build | see the PR's checks |
| Backend Tests | see the PR's checks |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
  - Rows come only from `public.homeless_resource`.
  - An unpublished relation answers `available: false`.
  - An empty result returns the 211 note, not a stand-in row.
- **Personal data:** clean.
  - The served columns are organization records.
  - The mart has no `email`, `contact_name` or `fax` column, so staff contact details stay in bronze.
  - User `lat`/`lon` stay out of logs and spans; a code comment says so, and the span records only the filter kind.
- **Destructive changes:** none. The PR adds one view to the publish list.

## Strengths
- Parameterised SQL throughout: tags are validated by regex and passed as a `text[]` parameter, and
  `jurisdiction_id` is validated too.
- The radius search filters on a latitude bounding box first, then on exact haversine distance.
- Domestic violence shelters stay reachable by area with their phone number, the safe way to list them.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **DV note on radius searches.** Every non-empty radius result carries the domestic-violence note, even where
  there's no such shelter nearby. That is harmless, and it tells the agent where to look.
- **Longitude bounding box.** The radius search has no longitude bounding box, so the latitude band does all the
  pruning. That is fine at this size (about 190k rows, under 1 s locally); add one if the table grows a lot.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2289. The UI part is split to #2314, with a dated line in the issue. `Closes #2289`. |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Public schema only | ✅ | The route reads `homeless_resource` through the API's search path (public). |
| OpenTelemetry | ✅ | One span, with no coordinates on it. |
| ODCS contract | ✅ | Regenerated with `python -m models.odcs --write`. |
| Docs | ✅ | API section in `homeless-resources.md`. |
| Tests | ✅ | 8 route tests. |
| Neon / prod | ✅ | Nothing published to Neon. That stays the owner's call. |

## Test Coverage
- `pytest tests/test_api_homeless_resources.py`: 8 passed.
- Live calls through the app against the local warehouse after `dbt run-operation publish_public_serving` (188,775
  rows):
  - state + tag
  - Tuscaloosa radius + tag, nearest first
  - two tags at once
  - an unknown jurisdiction, which returns the 211 note

## Verdict
approve
