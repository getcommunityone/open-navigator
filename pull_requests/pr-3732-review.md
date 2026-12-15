---
pr: 3732
branch: test/2162-caption-positions-against-parity
title: "test(api): caption-facts and positions count the same confident-against meetings"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: test(api): caption-facts and positions count the same confident-against meetings

## Summary
This PR adds the `db`-marked parity test that #2162 asks for. It runs the two routes' own SQL builders on a throwaway Postgres over one set of synthetic rows, and asserts equal confident-against counts at national, state and city level. It changes no served code. The issue stays open (`Refs`) for the owner's decision on the unused `public_*` fields, and the decisions page says so.

## Scope of Change
- Files changed: 3 (about +130), test and docs only
- Areas touched: tests, web_docs, pull_requests
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The rows are synthetic and live only in a temp table inside a rolled-back transaction. Nothing touches the shared seed.

## Strengths
- It uses the routes' real builders and the route's own city normalisation, not copied SQL, so the test follows the code if either query changes.
- It covers the edge cases where the two queries could diverge: the null state, the confidence threshold, `excluded_no_item`, and the city, county and school district.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The test compares the builders, not the full HTTP responses. Caption-facts switches to v4 readings for topics that have them, but data centers read `data_center_meeting_lean`, which is the path tested here.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `test/2162-…`, `Refs #2162` (the owner decision is left open) |
| Conventional Commits | Yes | |
| No fabricated data | Yes | Test-only fixtures |
| Docs | Yes | `story-captions.md` |
| Tests | Yes | 27 passed locally with `REQUIRE_DB_TESTS=1` |

## Test Coverage
`REQUIRE_DB_TESTS=1 pytest tests/db/test_caption_positions_against_parity_2162.py tests/db/test_city_scope_db.py`: 27 passed (Postgres 16, Python 3.11).

## Verdict
approve. Merge once the required checks are green.
