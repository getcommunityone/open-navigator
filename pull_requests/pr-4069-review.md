---
pr: 4069
branch: feat/1292-meetings-by-reading
title: "feat(api): list the meetings behind a topic story's position bar"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: api-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(api): list the meetings behind a topic story's position bar

## Summary
Adds `GET /api/topics/{topic}/meetings-by-reading`, the list behind each "Who spoke" bar on a topic story, and fixes
the contract's open endpoint name for #1292. Scope, side and proposition are resolved exactly as `caption-facts`
resolves them, and each reading filters on the same SQL fragment as its `public_<reading>_meetings` count. So `total`
equals the bar for v1 and v4 topics, data centers included. The reviewer traced the parity, the parameter numbering
and the LATERAL join, and found nothing blocking. Two nits are fixed in the review commit; one is left as a note.
Verdict: approve with nits.

## Scope of Change
- Files changed: 4 (+~410 / -0), plus this review
- Areas touched: api, tests, web_docs
- Commits: 920af5e feat(api): list the meetings behind a topic story's position bar; the review commit (nit fixes and this file)
- Range reviewed: `8d732984e..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read on the head commit before merge |
| Documentation Build | read on the head commit before merge |
| Backend Tests | read on the head commit before merge |
| API Types | read on the head commit before merge |
| PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Rows come from the marts; a missing title or date is null.
- Personal data: clean. Rows carry a meeting's place, date and title, which are public records. No speaker names.
- Destructive data changes: none. The route is read-only.

## Strengths
- `test_v1_reading_uses_the_caption_facts_fragment` and `test_v4_reading_filters_the_side_stance_column` assert the
  list's filter against the count's own SQL, so a later change to either side fails a test.
- The `resolve_proposition` default is shared, so the drill can never open a different question than the bar counts.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Fixed: `topic_reading_meetings.py` `build_v4_sql`: the title subselect had `LIMIT 1` with no `ORDER BY`, so a meeting
  with several topic rows could show a different title between calls. It now takes the first non-null title in order.
- Fixed: the span now carries `reading.city`, `reading.side` and `reading.proposition`.
- Note: in the v4 list, the LATERAL date lookup runs for every matching row before `ORDER BY ... LIMIT`, which may
  be slow at national scope. The date is needed for the sort, so the fix (a dated column on the reading mart) belongs
  with the dbt work, not here.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1292-…`, `Refs #1292`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | n/a | API route |
| dbt for transformations | ✅ | Reads marts; no SQL logic beyond the existing caption-facts fragments, which it imports |
| Naming | ✅ | `state_code` served |
| Keys | n/a | No model change |
| Calendar years | ✅ | Date served as an ISO string |
| Scope label matches filter | ✅ | Response echoes `state_code`, `city`, `side`, `proposition` for the drill's header |
| Match evidence on filtered tiles | n/a | A count drill, not a content filter |
| Docs | ✅ | `data-stories.md` ("Tap a number") |
| Telemetry and logging | ✅ | Span with attributes, `record_exception`, loguru |
| Tests | ✅ | 14 new |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
Local: `pytest tests/test_api_topic_meetings_by_reading_1292.py tests/test_api_topic_caption_facts.py` (62 passed);
`ruff` clean on the new files. No warehouse here, so live totals weren't compared with caption-facts; the fragment
tests stand in for that.

## Verdict
approve-with-nits: merge once the four required checks are green.
