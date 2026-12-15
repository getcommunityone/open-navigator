---
pr: 3723
branch: feat/2217-meeting-event-jsonld
title: "feat(seo): schema.org Event markup on meeting pages"
author: cloud worker 9 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(seo): schema.org Event markup on meeting pages

## Summary
Adds a generic `RouteMeta.jsonld` list rendered by `render_index` after the BreadcrumbList, and fills it on meeting
pages with a schema.org `Event` built only from the warehouse row. Missing values are left out, and a meeting with no date
or a student event gets no block. `</` is escaped. Tests cover the full object, its order, the escaping and the
missing values; the runbook and the structured-data table are updated. Approve with nits.

## Scope of Change
- Files changed: 4 (+~120 / -1)
- Areas touched: api, tests, web_docs
- Commits: feat(seo): schema.org Event markup on meeting pages
- Range reviewed: `origin/main..feat/2217-meeting-event-jsonld`

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks on head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every field comes from the row; `addressCountry: "US"` is a constant of the product (US places only), not a figure.
- Personal data: clean (body names, places and dates of public meetings).
- Destructive data changes: none.

## Strengths
- No new SQL: it reuses `MEETING_SQL`'s columns.
- The same `</` escaping as breadcrumbs, with a test using a hostile body name.
- Respects the student-event rule (#2021): a noindex meeting gets no Event.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `eventAttendanceMode`, which the issue lists, is omitted because no warehouse column carries it. It's documented in the code, the docs and the PR. If a column for it is added later, fill it then.
- Google may warn that `streetAddress` (optional) is missing; we don't hold a meeting venue address.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2217-…`, `Closes #2217` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Telemetry and logging | n/a | no new route |
| Docs | ✅ | `operations/seo-sitelinks.md` |
| Tests | ✅ | 3 new tests in `tests/test_seo.py` |

## Test Coverage
`pytest tests/test_seo.py`: 67 passed on Python 3.11. `ruff check` is clean on the changed files. Not run: the Rich Results Test
on a deployed page (owner step 3 in the runbook).

## Verdict
approve-with-nits. Merge when the required CI is green.
