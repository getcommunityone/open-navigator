---
pr: 5655
issue: 5549
branch: fix/5549-body-name-not-tuscaloosa
title: "fix(dbt): clear a leftover Tuscaloosa label from other cities' meetings"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code (self-review)
head_sha: d79a89700d7c917fb5f3d2b7ba91cee7000da1b4
verdict: approve-with-nits
---

# PR Review: clear a leftover Tuscaloosa label from other cities' meetings

## Summary

`event_meeting.body_name` is cleared when it names Tuscaloosa and the meeting is another place's. A `post_hook` does it,
because the table is append-only and the two wrong rows are already stored.

## Checked

- The db tests failed before the fix and pass now. They run the real macro and the real dbt test.
- Whole suite: 13,593 passed, 117 skipped. The data contract is current.
- The hook runs after the one that copies `body_name` onto stored rows, and a test holds that order.
- Grain, columns and types are unchanged.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in the code. After merging, `event_meeting` and `decision_clip` must be rebuilt, and the number of names cleared
checked on the warehouse. The issue found two. The whole dbt project could not be parsed here.

### 🔵 Nit (Minor)

- A Tuscaloosa meeting with no place and no city on record loses its body's name too. The issue asks for this, and
  `jurisdiction` has worked that way since #593.
