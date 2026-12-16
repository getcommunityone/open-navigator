---
pr: 4070
branch: feat/3978-entertainment-locations-api
title: "feat(api): venues and parks grouped by kind for the Entertainment map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(api): venues and parks grouped by kind for the Entertainment map

## Summary
Adds `GET /api/entertainment/locations`, grouping OpenStreetMap venues and parks on the server per kind, with the ODbL
credit and coverage note on every answer, and `available: false` until the mart is published. It reuses the camera
layer's grid helpers and the health-center route's shape. Fixture tests cover each branch. Verdict: approve.

## Scope of Change
- Files changed: 5 (+~400 / -1)
- Areas touched: api / tests / web_docs
- Commits: d1f9f4a feat(api): venues and parks grouped by kind for the Entertainment map
- Range reviewed: `a598a82..d1f9f4a`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. No stand-in places; the meeting count is omitted rather than 0. Places are public venues and parks.

## Strengths
- Per-kind grouping keeps the colour/shape legend honest: a group is one kind.
- Unsafe `source_url` values are dropped; unknown kinds from the mart are skipped.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `ruff check` reports B008 on the `kind` Query default, the same pattern as `care_links.py`; CI doesn't run ruff.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3978-…`, `Refs #3978` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Reads `public` | Yes | `entertainment_location`, `jurisdictions` |
| Telemetry and logging | Yes | span `entertainment.locations`, loguru |
| Docs | Yes | `entertainment-locations-layer.md` |
| Tests | Yes | 7 fixture tests |

## Test Coverage
`pytest tests/test_api_entertainment_locations_3978.py` 7 passed.

## Verdict
approve: merge once the required checks are green.
