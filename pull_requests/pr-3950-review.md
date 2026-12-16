---
pr: 3950
branch: feat/237-ordinance-detail-api
title: "feat(api): GET /api/ordinances/{ordinance_uid} detail with amendments (#237)"
author: claude (cloud worker 6)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(api): GET /api/ordinances/{ordinance_uid} detail with amendments (#237)

## Summary
This adds the ordinance detail endpoint against the CORE-1.1.1 marts. The contract was recorded on the issue before the first commit. Every served field comes straight from the mart: nothing is derived, and the status is never inferred. The route keeps the unpublished state, an unknown id and a database failure apart. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (route, two registrations, tests, docs)
- Areas touched: api, web_docs
- Commits: ec061d3bcf03 feat(api): GET /api/ordinances/{ordinance_uid} detail with amendments (#237)
- Range reviewed: `f9804fab5446..ec061d3bcf03`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The route has no constants, and missing data is `null` or `available: false`. The ordinance in the tests is a marked fixture.
- Personal data / privacy: clean. Ordinances are public law.
- Destructive or bulky data changes: clean.

## Strengths
- The status rule from `ordinance-schema.md` (null rather than a guess, `status_raw` kept) carries through to the wire, and a test pins it.
- A 404 doesn't run the amendment query.
- Dates go out as ISO strings, matching how the API serves other dates.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The route can't return data until both marts are in `publish_public_serving`. That is a dbt change, listed as the next step.
- `full_text` can be long. If a pilot city's ordinances run to hundreds of KB, the detail page slice may want a `text_excerpt` list endpoint beside it. Not needed for one-at-a-time detail.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #237, `feat/237-ordinance-detail-api`. Contract added as a dated line on the issue. `Refs`, because this is one task of the story |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Read the governed layer | Yes | `public` relations only |
| Docs | Yes | `ordinance-schema.md` |
| Telemetry and logging | Yes | OTel span; `loguru` |
| Tests | Yes | 6 new tests |

## Test Coverage
I ran `tests/test_api_ordinance_detail_237.py` locally (6 passed). `ruff check` is clean on the new files.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
