---
pr: 5660
branch: fix/5659-nightly-all-channels
title: "fix(youtube): the nightly new-video pass covers cataloged channels with no stored video"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: abe962102a0955d7ae90c10f0d8b3436317776c7
verdict: approve
---

# PR 5660 review

## Summary
The nightly pass now checks 3,403 channels that Discover had found but nothing looked at again.

## Scope of Change
- One new read-only query in `catalog_channels.py`, its use in `continuous.py`, and a 45-day limit on a channel's first check.
- No table, route or screen changes.

## Checks
- Local warehouse, read-only: 9,216 channels before, 12,619 after, 0 lost, 0 moved to another place.
- A second reviewer found that special districts with stored videos were still left out; they are now in, and labelled
  as special districts rather than cities.
- Channels flagged as junk or non-government, guessed from a name, or tied to several places stay out, each with a test.
- Bronze is only read. Video rows are written the same way as before.
- About 3,400 more YouTube units a night, within the 60,000 allowed.

## Findings
- Blocking: none.
- Nit: a first page with both recent and older uploads restarts at that page in the history step, one repeated unit per channel.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
