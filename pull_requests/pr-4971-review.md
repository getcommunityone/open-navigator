---
pr: 4971
branch: feat/4969-place-scope-archive-union
title: "feat(api): include Archive.org matched meetings in place_meeting_ids_sql"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve
---

# PR Review: feat(api): include Archive.org matched meetings in place_meeting_ids_sql

## Summary
Adds a `UNION` in `place_meeting_ids_sql` joining `event_meeting` to `meeting_internet_archive` on
`pia.youtube_video_id = pm.video_id` for `pia.jurisdiction_id = {param}`, so place-scoped queries include meetings
matched to a jurisdiction through Archive.org. Also updates the module docstring and `test_api_places_4204.py`.
Verified locally with `pytest` (16 passed) and `ruff check` (all checks passed). Approve.

## Scope of Change
- Files changed: 2 (+13 / -3, excluding this review file)
- Areas touched: api (`place_scope.py`), tests (`test_api_places_4204.py`)
- Commits:
  - 6bd106e74 feat(api): include Archive.org matched meetings in place_meeting_ids_sql

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | read before merge |
| Backend Tests (Python) | read before merge |
| API Types (OpenAPI -> TypeScript) | read before merge |
| CodeQL | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Queries the existing `meeting_internet_archive` dbt mart.
- Personal data / privacy: clean.
- Nonprofit and neutral: clean.
- Destructive or bulky data changes: clean. Read-only subquery.

## Strengths
- Minimal, parameterized change matching the existing `UNION` pattern in `place_meeting_ids_sql`.
- Docstring updated alongside the code.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #4969`; four parts |
| Conventional Commits | Yes | Proper scope and summary |
| No fabricated data | Yes | Scan clean |
| Tests | Yes | Updated `test_meeting_scope_by_id_replaces_the_name_match` |

## Test Coverage
`pytest tests/test_api_places_4204.py -q`: 16 passed.
`ruff check api/place_scope.py tests/test_api_places_4204.py`: All checks passed.

## Verdict
approve. Merge when the required checks are green.
