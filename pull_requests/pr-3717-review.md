---
pr: 3717
branch: docs/3178-topic-place-meeting-counts
title: "docs(dbt): say why topic_place_meeting and topic_meeting_year count different meetings"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve
---
# PR Review: docs(dbt): say why topic_place_meeting and topic_meeting_year count different meetings

## Summary
#3178 can be closed in either of two ways: align the two tables, or write a dated note that says why they differ
and which surface uses each, and why no test applies. This PR takes the note route. It adds a section to
`meeting-reading-tables.md` that compares the two tables on five axes and maps each API surface to its table. It
explains why a totals test can't hold, and opens #3716 for the real alignment, which needs a warehouse rebuild. The
only SQL-file change is a comment. Approve.

## Scope of Change
- Files changed: 2 (+35 / -0)
- Areas touched: web_docs / dbt_project (comment only)
- Commits: docs(dbt): say why topic_place_meeting and topic_meeting_year count different meetings
- Range reviewed: `origin/main..docs/3178-topic-place-meeting-counts`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | see PR checks on the head commit |
| Frontend Build / Backend Tests / API Types | no code change; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The only figures quoted (93/107, 216/380, 306/176) are the measured ones from the #3176 comment the issue cites.

## Strengths
- Each claim was traced to code: the append-only incremental config (`_schema_topic_place_meeting.yml`, `is_incremental()` filter), `count(distinct video_id)` vs `meeting_key`, the `#472` date filter, and the channel-attribution join.
- It is honest about what wasn't measured, and it turns the defect (the stale incremental build) into its own issue.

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
| Issue first | ✅ | `docs/3178-...`, `Closes #3178`; follow-up #3716 |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Docs | ✅ | under `web_docs/docs/development/` |
| Tests | n/a | no behaviour change; the note explains why no totals test applies (Done when, option 2) |
| Other rows | n/a | |

## Test Coverage
No code change. The Docusaurus build runs in CI.

## Verdict
approve: merge when the required checks are green.
