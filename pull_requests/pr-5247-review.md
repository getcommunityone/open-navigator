---
pr: 5247
branch: fix/5193-rescan-cleaned
title: "fix(topics): scan a transcript again when its text was cleaned (#5193)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 536afbaa487f74c9c73d8dd0a9b296b5d2d87a6b
verdict: approve-with-nits
---

# PR Review: fix(topics): scan a transcript again when its text was cleaned (#5193)

## Summary
The topic scan log now holds each transcript's length, so a transcript whose text was cleaned in place is scanned once more.

## Checked
- The same length test is in all five places that ask "was this scanned?": both legs of the topic model, the batch
  macro, the log model and the coverage test. If one lacked it, the two models would pick different videos.
- `event_documents` has one transcript per video (370,938 rows, 370,938 videos, none without a length), so a second,
  shorter transcript can't keep a video in the queue for ever.
- Local warehouse, batch of 200: 51 seconds, 24 of 24 checks pass. The log's empty lengths went from 6,961 to 6,761 and
  all 200 videos were LocalView ones.
- `tests/db` and the nightly job tests: 313 pass, 1 skipped. The new tests cover a cleaned transcript, and an older log
  gaining the column twice without a change the second time.
- Scans: no secrets, no personal data, no made-up figures, nothing served changes shape.

## Findings
### Blocking
None.
### Nits
- A clean-up that makes a text lose a topic phrase would leave that old link in place, because only a newer
  `created_at` removes links. Taking out caption stamps only joins phrases, so it doesn't happen here.
- A clean-up that leaves the length exactly the same would not be noticed.

## Verdict
**approve-with-nits**
