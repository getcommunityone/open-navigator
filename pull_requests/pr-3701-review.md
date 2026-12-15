---
pr: 3701
branch: feat/2523-mcp-data-center-sites
title: "feat(mcp): data center sites near a place in local_issue, with directions"
author: cloud worker 10 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---
# PR Review: feat(mcp): data center sites near a place in local_issue, with directions

## Summary
The PR adds a `sites` section to the MCP `local_issue` tool for the `data-centers` topic. It is built from the existing
`GET /api/data-centers/site-points?state=`. Without a point, the section lists the sites whose city (or county, for
a county place) is the place. With a latitude and longitude, it lists the sites within 50 miles, nearest first. Each
site carries `directions_url`, `source`, `license` and a `credit` line. The point is not sent to the API, kept or
returned. The behaviour matches the issue's Done when, and the tests cover it. Verdict: approve.

## Scope of Change
- Files changed: 4, about +190 / -9, plus this review file
- Areas touched: packages (mcp-server), web_docs
- Commits: 54bd891f7 feat(mcp): data center sites near a place in local_issue, with directions and credit
- Range reviewed: `474608704..54bd891f7`

## CI Status
| Check | Status |
|---|---|
| PR conventions | success |
| Frontend Build / Documentation Build / Backend Tests / API Types | read before merge (see the PR's checks) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every site field comes from the API row, and a missing value stays null. An empty place
  says so and gives the state's real count.
- Personal data: clean. The person's coordinates are used in-process for the distance only. A test asserts that no
  API call carries them and that the answer doesn't echo them.
- Destructive data changes: none.

## Strengths
- Reuses the shared `directions_url` helper (#2522), so the links match `find_help` and `get_directions`.
- A failing or unpublished source gives `available: false`, and the other sections still answer.
- The section appears only for `data-centers`. The other topics are unchanged (tested).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `help.py` `_sites_section`: the place match compares city and county names after stripping a trailing
  "county/parish/borough/city/town". A site whose source spells the city differently ("St. Louis" vs "Saint Louis")
  won't match by name. The fallback note points the reader to coordinates. A jurisdiction-id filter on
  `site-points` would be exact, but it needs an API change outside this issue.
- The 50-mile radius is a constant (`SITES_RADIUS_MILES`), not a parameter. That's fine for now.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `feat/2523-...`, `Closes #2523`; the issue has all four parts |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | scan above |
| New Python in `packages/` | yes | `packages/mcp-server` |
| dbt for transformations | n/a | no SQL |
| Naming | yes | `state_code`, `source_url` |
| Keys / Calendar years | n/a | |
| Docs | yes | `web_docs/docs/development/mcp-server.md` |
| Telemetry and logging | n/a | no new logging |
| Tests | yes | 5 new tests |
| Shared libraries | yes | the mcp-server suite was run; no other package imports `navigator_mcp.help` |

## Test Coverage
`packages/mcp-server/tests`, run locally (isolated env): 102 passed, 1 skipped, 1 failed. The failure is
`test_meeting_lookup_admin` needing `python-dotenv`, which the isolated env doesn't install; it fails the same way on
`main`. `ruff check` passes on the changed files.

## Verdict
Approve. Merge once the required checks are green.
