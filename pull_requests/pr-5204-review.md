---
pr: 5204
branch: fix/3272-remaining-meeting-copies
title: "fix(meetings): count two YouTube videos of one meeting once"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 9c7b7d0b8e8447827970bee645da02b4ab30f586
verdict: approve-with-nits
---

# PR Review: count two YouTube videos of one meeting once

## Summary

Two new rules in `meeting_source_map` merge a re-upload, a clip or a later part of a meeting onto one `meeting_key`.
Reviewed by the session that wrote it, not an independent reviewer.

## Checked

- **Wrong merges.** Title and date never merge alone. 120 merged pairs (70 near the cut-off) share their passages in the
  same order. 12 same-title pairs that are different meetings stay apart, held by a dbt test.
- **Keys.** No chains: every `meeting_key` is its own main copy (0 exceptions in the rebuilt table). A main video that is
  no longer recorded leaves the copy on its own key (unit test).
- **Both sides of the share.** `recorded_meeting_year` and `topic_meeting_year` read the same key. A topic heard only in
  Part 2 still counts for the meeting, since `topic_meeting` keeps one row per topic and key.
- **Pages.** A "Part 2" link keeps its own page (API test). Open Publica's copy is found from any part.
- **Paid reads.** A part never stands in for another part, so none is skipped.
- **Nightly job.** The three helper tables are built before the map. The pair table reads only new pairs; its first build
  took 232 seconds.
- **Tests.** dbt build PASS=69 with no failures; 101 related Python tests pass.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Mentions per meeting and trending words read only the part the count keeps. The docs page says so.
- `int_trending_term__meeting` was not rebuilt here, so `assert_trending_meeting_base_matches_recorded_year` will differ
  until the trending terms are next rebuilt by hand. The nightly job already leaves that test out.
- A pair is scored once, so a transcript replaced later keeps its first score.

## Verdict

**approve-with-nits**
