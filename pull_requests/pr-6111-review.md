---
pr: 6111
issue: 5993
branch: fix/5993-student-first-names-in-transcripts
title: "fix(privacy): a student's first name on its own is hidden in our own school transcripts"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: claude-code (self-review)
head_sha: 4ead7fdfd1252462ef9011a62a248065e07fabd3
verdict: approve-with-nits
---

# PR Review: a student's first name on its own is hidden in our own school transcripts

## Summary

Our own school transcripts now hide a student's first name that stands alone, with the rules Open Publica's transcripts already had.

## Checked

- Four of five new tests failed before the fix and pass now. A city's meeting is unchanged and officials keep their names.
- Whole Python suite: 15,870 passed, 120 skipped, 2 failed. Both also fail on `main`: #6109, and one that fails only when the suite is started in the background (it passes run directly).
- The filter is called once, in a thread, so a long meeting doesn't hold up other requests.
- All names and places in the tests are made up.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. No real transcript was read.

### 🔵 Nit (Minor)

- A word that is also a first name can read "a student" in a school meeting, as in other school passages.
