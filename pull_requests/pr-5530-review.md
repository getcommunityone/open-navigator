---
pr: 5530
branch: fix/5470-link-ai-read-meetings
title: "fix(dbt): link AI-read meetings to their government (#5470)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude-code
head_sha: b975720a3c21309a23a2c12fe5c431f243682b1c
verdict: approve
---

# PR Review: fix(dbt): link AI-read meetings to their government (#5470)

## Summary

Most of the unlinked meetings were waiting on a table nobody rebuilt. `event_meeting_jurisdiction` now builds each night
right after `event_meeting`, and `civic_event`'s own government id is a fourth, last source.

## Checked in the local warehouse

- 2,325 of 2,325 Reels clips have a town (2,135 before).
- 7,388 links: 6,784 from recordings, 420 from documents, 181 from YouTube, 3 from the new source. The three (two
  Snohomish council meetings, one Eau Claire County board) are right.
- The new source is used only when the older three have nothing, and only when state, name, kind and body agree.
- The AI reading's own government id is not used, and the page says so.
- The shrink guard is on the table that now rebuilds nightly, with a test.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in this change. 19 older links point to a government in another state (Boonville, Indiana to Boonville,
California). They come from `int_recorded_meeting`, not from this pull request, and none is on Reels. Added to #5526,
which already covers links to the wrong body.

### 🔵 Nit (Minor)

- `civic_event_body_conflicts` compares every city and town name in the state with the body's name. That is fine for the
  few hundred meetings that reach it; it would be slow on the whole table.

## Verdict

**approve**
