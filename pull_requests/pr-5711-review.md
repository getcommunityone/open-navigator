---
pr: 5711
issue: 5699
branch: feat/5699-archive-org-transcripts
title: "feat(ingestion): archive.org's free meeting transcripts, with their town, every night (#5699)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: f0278edd2c02b2c93bf389e2bc02bae423449bdc
verdict: approve-with-nits
---

# PR Review: archive.org's meeting transcripts, with their town, every night (#5699)

## Summary

Reads archive.org's own caption files for council, board, commission, committee and hearing meetings since January 2025, says which
government each belongs to, and does the same for new meetings every night at 2:00 a.m. Central. No model and no YouTube request.
Nothing is served yet (#5700).

## Scope of Change

`ingestion.internet_archive.captions` and `catalog`, `hosting.archive_meetings_nightly` with its service and timer, two intermediate dbt
tables, one line on the batch jobs page and in the daily brief, and the docs pages.

## CI Status

Read from the pull request's checks before the merge.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None open. Fixed during the review:

- One damaged caption file stopped the whole load. It is skipped and counted now, with a test.
- A meeting archive.org had no answer for was never asked again.
- Two downloads could run at once. The second one now asks for nothing (a lock on the captions folder).
- The town match ran out of temporary space on the local warehouse. State and town are matched together now, and it takes under 3 minutes.

### 🔵 Nits

- The first full download (started by hand before the lock existed) doesn't hold the lock, so the timer is installed only after it ends or
  with the lock held for it.
- About 1 in 13 of the meetings we also hold from YouTube have another town in our own record. In nearly all of the 40 largest groups our
  record is the wrong one: #5722.

## Neutrality and privacy

School and youth meetings and candidate events are left out by title. The transcripts go to bronze whole; nothing serves them until #5700
puts the privacy and content safety filters on them. The requests name `open-navigator`, go one at a time, and stop on a 403, a second
429 or a disk with less than 20 GB free. archive.org's API terms allow this use.

## Verification

- `pytest`: the two caption files and the nightly file. `vitest`: `stageReporting.test.ts`.
- The two tables built with `dbt build` on the local warehouse; counts by rule match the read-only trial (48,953, 37,686, 28,736 and 6,686).
- The channel rule tried on 7,908 recordings with a known town: 99.2% right. 81% of 2,656 transcripts say the town's name.
- The single-pass reader gives the same text on 90 real files as the old one, three times faster.
