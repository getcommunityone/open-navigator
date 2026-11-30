---
pr: 1600
branch: feat/1072-bill-meeting-pages
title: "feat(bills): show meeting-bill links on the bill, meeting and decision pages"
author: agent (Claude Code)
reviewed_at: 2026-11-30
reviewer: read-only reviewer subagent and the authoring agent (coordinator), against .claude/review-rubric.md
verdict: approve-with-nits
---

# PR Review: show meeting-bill links on the bill, meeting and decision pages

## Summary
Finishes #1072 on top of #1335's `meeting_bill_link` mart. It adds three read endpoints, puts "Discussed at meetings" on
the bill page and "Bills mentioned" on the meeting and decision pages, opens the bill page by `bill_uid`, adds the mart to
the Neon allow-list and documents the counts and a spot check. Every row shows a verbatim `<mark>` excerpt from the
mart, name-redacted, and missing data shows an explicit empty or unavailable state. The reviewer found nothing Critical
or Important. Two Minor findings were fixed on the branch. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 15 (+ this review)
- Areas touched: api, tests, web_app, web_docs, packages/hosting
- Commits: b018780a feat(bills): show meeting-bill links on the bill, meeting and decision pages; the review-fix commit with this file
- Range reviewed: `origin/main...feat/1072-bill-meeting-pages`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every value comes from `meeting_bill_link` or `bills`. A missing table returns `available: false`, and no link shows as "No recorded meeting has named this bill yet". Test fixtures stay in `tests/`.
- Personal data / privacy: `match_text` is meeting text. It is in `TEXT_FIELDS` and every endpoint returns through `redact_response` with the row's place, so the school-board rule applies. No enrichment and no new personal data.
- Destructive data changes: none. No dbt model changed. The Neon allow-list grows by one ~14 MB table, and the next sync's budget check still gates it.

## Strengths
- Links point at `bill_uid`, so a reader lands on the matched session, not the latest bill with that number.
- The meeting page counts agenda and minutes links as well as the recording.
- The live tests check the endpoint's total and ordering against the mart.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `MeetingBillLinks.tsx`, `DiscussedAtMeetings`: with a non-uid id the disabled query showed "No recorded meeting…" without asking. **Fixed**: it now renders nothing.
- `meetingBillLinks.ts`, `meetingLinkTarget`: a `decision` row's url is the relative `/decisions/<id>`, and it opened as an external new tab. **Fixed**: a relative url is now an in-app link, with a test.
- `meeting_bill_links.py`, the `VIDEO_BILLS_SQL` comment described a tie-break the mart grain makes impossible. **Fixed**: the comment is corrected.
- `MEETING_BILLS_SQL` ORs three predicates with no index on the mart. It costs nothing at ~14k rows. Left as is.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #1072. The branch is `feat/1072-bill-meeting-pages`, because the `feat/1072-meeting-bill-links` name is held by the old on-bills worktree. Follow-ups are #1598 and #1599 |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | The API route lives in `api/routes`; nothing goes in `scripts/` |
| dbt for transformations | Yes | The API only selects and filters the mart |
| Naming | Yes | `state_code` and `state` both served |
| Keys | Yes | No new model; the mart already declares PK/FKs |
| Calendar years | Yes | Dates go out as ISO strings |
| Scope label matches filter | n/a | Detail pages, no scope filter |
| Match evidence | Yes | `highlightSnippet(excerptAroundMark(...))`, no `dangerouslySetInnerHTML` |
| Docs | Yes | `web_docs/docs/development/meeting-bill-links.md` |
| Telemetry and logging | Yes | OpenTelemetry spans and loguru |
| Tests | Yes | API unit and live tests, plus a vitest util test |
| Shared libraries | Yes | `packages/hosting` tests: 50 passed |

## Test Coverage
- `pytest tests/test_api_meeting_bill_links.py`: 9 passed, including 2 live tests against the local warehouse.
- `pytest packages/hosting/tests`: 50 passed.
- `vitest src/utils/meetingBillLinks.test.ts`: 5 passed.
- `tsc --noEmit`: clean. `vite build`: passes.
- `dbt ls --select meeting_bill_link+`: no downstream models. `dbt test --select meeting_bill_link`: PASS=16.
- Not done: a browser screenshot of the three pages.

## Verdict
approve-with-nits. Merge when the required CI is green.
