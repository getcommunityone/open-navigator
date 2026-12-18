---
pr: 4539
branch: fix/4049-twinsburg-nyc-channels
title: "fix(youtube): file the Twinsburg and NYC Council channels and Seward's read meeting (#4049)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 8d253e91771fc8d672aeecd386eb4a677de61272
verdict: approve
---

# PR Review: Twinsburg, NYC Council and Seward placements (#4049)

## Summary

Three reviewed seed rows close the last open items of #4049. Net diff against main is 3 added lines and 1 removed;
the seed's mixed line endings are kept.

## Checks

- Seed tests pass; the placement check goes from 7 warnings to 0 after rebuilding the unprotected
  `meeting_video_jurisdiction`, `meeting_reading` and `topic_place_reading`.
- `assert_topic_place_reading_no_double_count_openpublica` passes (36 failures on the stale table before).

## Rules

- Each row carries evidence (titles, counts). No served names change; no protected model rebuilt.

## Nits

- None.
