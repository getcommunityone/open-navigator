---
pr: 4615
branch: fix/4523-nightly-meeting-list
title: "fix(nightly): rebuild the meeting list each night with a no-lost-rows check (#4523)"
author: claude
reviewed_at: 2026-12-18
reviewer: thread (self-review)
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: rebuild the meeting list each night with a no-lost-rows check

## Summary
Refs #4523. Adds the `nightly_meetings` selector and a step 4 build of it, so `meeting_browse` and the tables under it
move forward each night. `guard_no_lost_keys` rolls a model's transaction back if it would lose a key it had;
`recent_transcribed_meeting` gets `guard_no_shrink`.

## Findings
- 🔴 None.
- 🟡 Not yet run on the real warehouse or through `dbt parse`; the first supervised night is the proof the issue asks for.
- 🟡 Overlaps #4612 (`selectors.yml`, `nightly-rebuild-guard.md`) and #4592 (`recent_transcribed_meeting.sql`).
- 🔵 The key check scans each guarded table's key column once per run (index-backed), which adds some minutes on the
  transcript tables.
- 🔵 `meeting_browse` shows only analyzed meetings; un-analyzed new ones show through `recent_transcribed_meeting`.

## Scans
Secrets, fabricated data, personal data: none. Destructive changes: none; the change refuses row loss.

## Tests
- pytest 8 passed (`test_nightly_meetings_4523.py`, `test_protected_after_drop_tags_1825.py`).
- Hooks rendered and run on a throwaway Postgres 16: loss raises and rolls back; growth, first build and
  `allow_lost_rows` pass.

## Verdict
**approve-with-nits**, on hold for the owner: he asked to review it before merge, so no one self-merges it.
