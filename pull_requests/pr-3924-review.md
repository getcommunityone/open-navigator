---
pr: 3924
branch: feat/2837-business-help-points
title: "feat(api): GET /api/business-help/points for SBA business help offices (#2837)"
author: claude (cloud worker 6)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(api): GET /api/business-help/points for SBA business help offices (#2837)

## Summary
This adds the read endpoint for the planned Business help map layer. It follows the job-centers route (#2709) closely and uses the issue's table contract. While `public.business_help_office` doesn't exist, the endpoint returns an explicit empty state, so the API can merge before any data is loaded. It serves nothing invented and no people's details. The docs page says plainly that the source and terms aren't confirmed yet. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (route, two router registrations, tests, one docs page)
- Areas touched: api, web_docs
- Commits: 1ee5cde6f198 feat(api): GET /api/business-help/points for SBA business help offices (#2837)
- Range reviewed: `f9804fab5446..1ee5cde6f198`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time (CI regenerates the types; no frontend consumer yet) |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The route serves no constants except the source's name and its official URL. A missing table gives `available: false` with no points. The example office in the tests is a marked fixture.
- Personal data / privacy: clean. The SELECT lists office-level columns only, and a test checks that no email, phone, counselor or contact-name column is selected.
- Destructive or bulky data changes: clean.

## Strengths
- The empty state and the failure state are kept apart: unpublished means 200 `available: false`, an error means 503.
- The `kind` parameter is a `Literal`, so a bad value is a 422 before any query runs.
- OpenTelemetry span with state, kind and point count, as `api/CLAUDE.md` asks.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/lib/api.types.ts` isn't regenerated in this PR. The API Types job regenerates the file and type-checks it, and nothing in the frontend calls the endpoint yet. The next slice (the map layer) should commit the regenerated types with its consumer.
- `SOURCE_URL` points at the SBA's local-assistance finder, which is the official entry point but not yet a confirmed bulk source. The docs page says so. Update both when the loader's source is chosen.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #2837, `feat/2837-business-help-points`. `Refs`, because this is one slice |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | Explicit empty state |
| New Python in `packages/` | n/a | API route in `api/routes/` |
| Naming | Yes | `state_code`, `website_url` |
| Keys | n/a | No model yet. The contract on the docs page names PK `office_id` |
| Docs | Yes | `web_docs/docs/data-sources/business-help-offices.md`, kebab-case, frontmatter |
| Telemetry and logging | Yes | OTel span, `loguru` |
| Tests | Yes | 6 new tests |

## Test Coverage
`tests/test_api_business_help_points_2837.py`: shape, `by_kind`, the nameless-office label, the SQL guards, the state and kind filters and the 422, the unpublished table, an empty published table, and the 503. Run locally with `tests/test_api_job_resource_points.py`: 9 passed. `ruff check` is clean on the new files. The errors `ruff` reports in `api/app.py` and `api/main.py` were there before this change.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
