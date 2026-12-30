---
pr: 5681
branch: fix/5680-known-channel-no-search
title: "fix(discover): don't spend a YouTube search on a place whose channel we already hold"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: aba37fd84a02992264a5b51a90d4e30bee93b0bd
verdict: approve
---

# PR 5681 review

## Summary
A Discover run leaves out places whose channel is already in the catalog, so their search goes to a place that needs one.

## Scope of Change
- `load_missing_county_channels.py` (one read-only query at the start of a run), one test file and one doc page. No table, route or screen changes.

## Checks
- Counted against the real queue on 2026-12-30: 636 of 59,420 places. A sample of 45 were nearly all school districts and towns with a channel from their own record; where the catalog has a title, it names the place, with two exceptions (below).
- The skip runs before the website reader opens, so those places cost no website read either.
- Places known only from a stored video (56) or the registry (19) still get their search: a stored video can be another place's.
- The nightly new-video pass reads the same catalog rows (#5660), so a skipped place is still watched for meetings.
- An unreadable catalog leaves every place in the queue.

## Findings
- Blocking: none.
- In the sample, two channels are a shared or promotional one (Bremerton's regional access station, "eXplore Xenia"). Those places won't get a fresh search while that channel stands.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
