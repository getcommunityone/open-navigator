---
pr: 4537
branch: fix/3329-other-state-review
title: "fix(youtube): file the reviewed other-state misfilings outside Alabama (#3329)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 3f1921ae2f170975e4be4b47f2bed7805a88cfe9
verdict: approve-with-nits
---

# PR Review: other-state misfilings outside Alabama (#3329, first part)

## Summary

Adds 264 reviewed rows to `youtube_channel_attribution_override` for the real misfilings the other-state rule found
outside Alabama, and records the review (66 flags, the false positives, one open question) in the YouTube discovery
page. No model SQL changes.

## Checks

- Seed: no duplicate (channel_id, video_id) keys; not_null and relationships tests to `int_jurisdictions` pass.
- `assert_youtube_attribution_override_applied` passes.
- `assert_event_follows_youtube_override` lists 1,078 events, all from the new rows (871 channel rows, 207 video
  rows): expected until the owner runs the repair. The repair's dry run counts are in the PR.

## Rules

- Every row carries evidence (caption counts, titles), per #526/#3008.
- The repair writes to bronze and append-only marts: left to the owner, not run here.
- No new served names; docs updated in the same PR.

## Nits

- `other_state_check_states` is still AL only; widening needs a reviewed-false-positive list (issue stays open).
