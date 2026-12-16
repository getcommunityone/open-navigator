---
pr: 3876
branch: feat/2482-roll-call-extractor
title: "feat(ingestion): free roll-call extractor for minutes and transcripts"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (self-review against the rubric, findings verified with tests)
verdict: approve
---

# PR Review: feat(ingestion): free roll-call extractor for minutes and transcripts

## Summary

Refs #2482, first slice. `ingestion.meetings.attendance` (renamed from `roll_call` to stay clear of #3299's vote parser) reads minutes' `Present` lists and transcript roll calls
with regular expressions only. It returns rows that follow the `bronze_meeting_attendance` contract (renamed from `bronze_meeting_roll_call`, which #3299 took), and adds the
design page. There is no run, no database, no dbt and no served change. It isn't an owner-only merge.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. Every row quotes its `matched_text` at a tested `char_offset`. The test text is written
  for the tests.
- **Personal data:** a name is kept only with an official title. Untitled names, self-introductions, plain mentions
  and staff are dropped (tested). Nothing is stored or served by this PR.
- **Destructive changes:** none.

## Findings

One should-fix found in review and fixed in this PR: a staff entry after a run of members ("Planner Joe Smith")
would have inherited the members' title. Items holding a staff job word are now skipped
(`test_staff_in_a_present_list_do_not_inherit_a_member_title`).

### 🔴 Blocking
None.

### 🟡 Should fix
None remaining.

## Nits
- "Director" and "President" are member titles here (boards of directors, council presidents). A staff "Director of
  Finance" is caught by the staff-word guard only when written with a staff word. The hand check on real minutes
  (still to do) should look at this.
- A transcript roll call with a first name only ("Councilmember Jo? Here.") keys on that word. The mart's match to
  roster surnames will need to allow for it.

## Checks
- `pytest packages/ingestion/tests/test_attendance_2482.py`: 10 passed.
- Ruff is clean.
