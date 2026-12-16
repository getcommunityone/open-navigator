---
pr: 3939
branch: feat/1292-meeting-mentions-by-meeting
title: "feat(api): meeting-mentions lists one row per meeting with a total"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: api-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(api): meeting-mentions lists one row per meeting with a total

## Summary
This PR adds `group=meeting|passage` and `offset` to `GET /api/data-centers/meeting-mentions`, and a `total` to its
response. With `group=meeting` the list holds one row per meeting, its first passage, so its length equals
`counts.meetings`. Otherwise `total` is `counts.passages`.

The default request is unchanged: same SQL, same params. The reviewer found no Critical or Important defects.

## Scope of Change
- Files changed: 3 (+109 / -10)
- Areas touched: api, tests, web_docs
- Commits:
  - 3b2b9dc feat(api): meeting-mentions lists one row per meeting with a total
- Range reviewed: `origin/main...3b2b9dc`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. `total` is the endpoint's own count, and it is null when the table is missing or for
  map quotes, never 0.
- **Personal data:** clean. `redact_response` and `TEXT_FIELDS` are unchanged.
- **Destructive data changes:** clean. The change is read-only SQL.

## Strengths
- The grouped rows equal `counts.meetings` exactly. They use the same `where_sql`, and `video_id` is not null in the
  mart's schema.
- `DISTINCT ON` takes each meeting's first passage, and the outer order is deterministic, so paging is stable.
- The rows' downstream extras (summary, lean, related bills) key on fields the grouped rows still carry.
- OpenTelemetry span attributes for `group` and `offset`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `total` is null when the mart is missing. The UI drill must show that as unavailable, not 0, as the existing
  record drills already do (`available: total != null`). This is noted for the drill slice, which is listed on #1292.
- `offset` has no upper bound. That matches the sibling routes (`/sites`, `/agenda-items`, …).
- The meetings tile shows read meetings when the readings are known (#2077). Its drill is listed as remaining work on
  #1292, and the PR body and the doc say so. It stays on #1292 rather than a new issue, because that issue already
  holds it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1292-…`; `Refs #1292` (a slice); the issue has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | n/a | No UI change |
| Docs | ✅ | `web_docs/docs/guides/data-stories.md` |
| Telemetry and logging | ✅ | Span attributes |
| Tests | ✅ | 6 new tests |

## Test Coverage
I ran these locally (Python 3.11): `tests/test_api_data_center_mentions_by_meeting_1292.py`,
`test_api_data_center_meeting_mentions.py`, `test_api_story_map_quotes.py` and
`test_api_data_center_drill_paging_1292.py`. 54 passed and 3 skipped (DB tests, no local Postgres).

## Verdict
**approve-with-nits.** Merge once the required checks are green.
