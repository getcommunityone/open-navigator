---
pr: 3268
branch: fix/3260-pass2-latest-per-meeting
title: "fix(dbt): one latest passed Pass 2 report per meeting across prompt versions (#3260)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): one latest passed Pass 2 report per meeting across prompt versions (#3260)

## Summary
`is_latest_passed` in `stg_meeting_pass2` now partitions by `video_id` and `passed`, so the newest passed report wins
across prompt versions. A pass2-v2 sides re-read replaces the v1 read of the same meeting instead of duplicating it in
`meeting_reading`, `_side`, `_vote`, `_turn` and `topic_place_reading`. The rule lives in a macro that a new test also
uses on a fixture. Built locally with 57 passing nodes. Verdict: approve.

## Scope of Change
- Files changed: 7 (dbt staging model, macro, new test, two schema ymls, ODCS contract regeneration, one doc)
- Areas touched: dbt_project, web_docs
- Commits: `fix(dbt): one latest passed Pass 2 report per meeting across prompt versions (#3260)`
- Range reviewed: `origin/main..fix/3260-pass2-latest-per-meeting`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the PR head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Fixture rows exist only in a dbt test.
- Personal data: clean. No column added or exposed.
- Destructive data changes: none. Only the named models were rebuilt through dbt.

## Strengths
- One rule, one macro, shared by the model and its test.
- A failed newer report cannot win (partition includes `passed`).
- Ties break deterministically.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions
- The marts' primary key stays `(video_id, prompt_version)`. It is now also unique on `video_id` alone, which the new test checks; a key change would ripple to the FKs and is not needed.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `fix/3260-...`, `Closes #3260` |
| Conventional Commits | Pass | co-author trailer present |
| dbt for transformations | Pass | |
| Keys | Pass | PK and FKs unchanged and green |
| Docs | Pass | `meeting-reading-tables.md` updated |
| Tests | Pass | new singular test, fixture with v1, v2 and a failed v2 |

## Test Coverage
`dbt build` of stg_meeting_pass2, int_meeting_reading_heard_name, the four meeting_reading marts and
topic_place_reading with their tests: PASS=57 ERROR=0. meeting_reading 315 -> 315, meeting_reading_side 351 -> 351.

## Verdict
approve.
