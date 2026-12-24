---
pr: 5220
branch: feat/2733-openpublica-start-times
title: "feat(dbt): start Open Publica quotes where the topic is said"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude-code
head_sha: 9584f9a6656f8fdbeaf6aa8beb8b3ce6e5625c56
verdict: approve-with-nits
---

# PR Review: start Open Publica quotes where the topic is said

## Summary

A macro fills empty start times from Open Publica's stored segments, and the model reads the same segments when it cuts a
quote again. Reviewed by the session that wrote it, not an independent reviewer.

## Checked

- **Right moment.** 196 of 200 random quotes have their words between 30 seconds before and 60 seconds after the start.
- **Only empty values are filled.** Links that already had a start are not touched (test). The list of links that were empty
  is saved in `data/cache/batch_jobs/openpublica_start_2733/null_start_ids.csv.gz`, so the run can be undone.
- **Other sources.** The fallback applies to `openpublica:` videos only; a LocalView transcript without timings stays empty
  (test).
- **Nightly time.** On 525 Open Publica links the model took 22.2 seconds against 8.7 before, about 0.03 seconds more a link.
  A night of 10,000 Open Publica transcripts would add about half an hour, inside the job's 4-hour limit.
- **Related tests.** All 454 tests in files that name `topic_transcript_link` pass; one needed the new input table.
- **Privacy.** Only the start and text of a segment are read. Speaker names are not carried.

## Nits

- 4 of the 200 sampled quotes start at an earlier mention of the topic, not at the quoted words.
- A second run tries the 16,332 links without a match again, at a few minutes' cost.
