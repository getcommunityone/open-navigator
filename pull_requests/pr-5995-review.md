---
pr: 5995
issue: 5911
branch: fix/5911-open-publica-single-redaction
title: "fix(privacy): an Open Publica transcript is filtered once with all we know of its place"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code (self-review)
head_sha: ee0e937ece28a0ff474061f4b67dbf5e24b98de4
verdict: approve-with-nits
---

# PR Review: an Open Publica transcript is filtered once with all we know of its place

## Summary

The Open Publica transcript on the meeting page is filtered once, in a thread, with the place and type both sources know.

## Checked

- Six of seven new tests failed on `main` and pass now: a school district known only by its type, an official kept by the
  place `event_documents` knows, one pass off the event loop, and a name split over two lines.
- Whole suite: 15,638 passed, 120 skipped. One test fails in this container on `main` too (its background shell ignores the interrupt the test sends); it passes run normally.
- Every caller of `unredacted_transcript` was checked: the fallback and Open Publica's own route, and both filter.
- The #5801 tests keep all their assertions.
- `redact_text` gives the same answers: a test compares it with `redact_cues` line by line.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None here. #5993: our own transcripts of school meetings don't get the first-name rule yet.

### 🔵 Nit (Minor)

- A line that loses a name can now be left out whole in a school's meeting, when it also names a faith. That is the #2021 rule.
