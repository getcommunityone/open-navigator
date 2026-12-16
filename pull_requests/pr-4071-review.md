---
pr: 4071
branch: feat/3973-load-pass1-turns
title: "feat(llm): load a finished Pass 1 transcript's turns without a Pass 2 report"
author: jcbowyer (cloud worker 3)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve-with-nits
---

# PR Review: feat(llm): load a finished Pass 1 transcript's turns without a Pass 2 report

## Summary
Adds `--pass1-unread` to `llm.claude.load_pass2`: meetings with a finished Pass 1 transcript and no loaded Pass 2
report get their turns loaded from the transcript Pass 2 would read, numbered the same way, into the existing turn
table. Served marts still join turns only to the latest passed read, so nothing unread reaches the site. File-only
tests; no model, no database. Approve with a nit.

## Scope of Change
- Files changed: 3 files changed, 148 insertions(+), 3 deletions(-)
- Areas touched: packages (llm), web_docs
- Commits: a676f90 feat(llm): load a finished Pass 1 transcript's turns without a Pass 2 report
- Range reviewed: `1d2823d81..a676f90`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read from the PR before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: names stay whole in bronze, as for read meetings
  (AGENTS.md: privacy applies where served); verified that every served model reading
  `stg_meeting_pass2_turn` joins to `is_latest_passed` (`meeting_reading_turn`, `meeting_reading_side`,
  `int_meeting_reading_heard_name`, and `meeting_reading`'s count on the read's transcript_id). Destructive: clean (upsert only).

## Strengths
- Same transcript choice as Pass 2 (`_latest_transcript`) and same numbering, so a later read upserts onto the same keys.
- A meeting without a snapped copy is skipped rather than loaded from a different file.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Two admin readers use the bronze turn table directly: the batch-jobs "speaker-labelled" count (intended to include
  these) and `read_review`'s role-review set, which will now also offer unread meetings' turns for role review. That
  is admin-only and labels Pass 1's own roles, so it is fine, but worth knowing.
- If Pass 2 later reads a newer snapped transcript, the older transcript's unread turns stay in bronze under their own
  `transcript_id`; the marts ignore them.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch and PR name it | ✅ | `Refs #3973` |
| Conventional Commits | ✅ | |
| No paid run, no Claude call | ✅ | file reads only |
| No new tables (issue contract) | ✅ | |
| Docs with the change | ✅ | `batch-jobs-stage-counts.md` |

## Test Coverage
`test_load_pass1_unread_3973.py`: newest snapped copy chosen, read and unfinished meetings left out, keys match a
later read, a failed report doesn't hide the meeting, CLI dry run and write path (write faked).

## Verdict
approve-with-nits: ready to merge once the required checks are green.
