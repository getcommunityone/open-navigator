---
pr: 5223
branch: fix/3010-two-channel-copies
title: "fix(meetings): count a meeting on two YouTube channels once"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude-code
head_sha: bc06396094e60ac21543ae2c955db7f37bee3ae0
verdict: approve-with-nits
---

# PR Review: count a meeting on two YouTube channels once

## Summary

Two new intermediate models compare transcripts by a sample of their words, and the match table joins videos that share
most of them. Reviewed by the session that wrote it, not an independent reviewer.

## Checked

- **Wrong merges.** 22 pairs scoring 0.50 to 0.60, 22 on different dates and the 12 largest groups were read by hand on the
  first build: each is one meeting. After the linking was rewritten, the largest groups and 20 indirect links were read
  again by title and date.
- **Nothing came apart.** All 6,888 old matches still share a key. A first version had separated nine; the cause is fixed
  and has a unit test.
- **No chains.** No main video has a row of its own (0 of 12,616).
- **Counts.** Recorded meetings 346,225 to 340,497, topic meetings 2,204,862 to 2,182,889. The set of sources is unchanged,
  so no video is dropped.
- **Nightly time.** The match table takes about 5 seconds and the fingerprints read at most 5,000 new transcripts, about
  57 ms each, so under 5 minutes on a full night.
- **Tests.** dbt build PASS=70 for the changed marts and PASS=25 for the match table; 102 related Python tests pass.
- **Privacy.** Fingerprints are hashes of words, kept in the intermediate schema and not served.

## Nits

- A transcript replaced later keeps its first fingerprint, and a video whose date is corrected later is only compared
  again when a neighbour is new.
- The comment marts still count by video. That is the second pull request, and #3010 stays open for it.
