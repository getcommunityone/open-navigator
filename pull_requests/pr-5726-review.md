---
pr: 5726
issue: 5706
branch: feat/5706-speaker-steps
title: "feat(api): the batch jobs page lists every source of speaker labels, and archive.org transcripts (#5706)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 87757a01b28c99673d00e5af4232372d81b7b2ff
verdict: approve-with-nits
---

# PR Review: every source of speaker labels on the batch jobs page (#5706)

## Summary

The speaker step counted only Gemini's labels, about 2,900 meetings. It now adds Open Publica's labels, the names our rules add and VidNavigator's one run, shows a line for each, and counts a meeting once: 68,238. archive.org becomes a source on the Transcripts step.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`: `SPEAKER_SOURCES`, `_diarized_by_state`, `_speaker_sources`, archive.org in `HELD_SOURCES` and in the 24-hour count.
- `api/routes/batch_jobs.py`: `sources` on a stage row, `added_24h` on a breakdown line.
- `ingestion.youtube.vidnavigator_speakers`: loads the saved answers into `bronze.bronze_vidnavigator_speaker_read`.
- `core_lib.notify.daily_brief`: the daily minimums watch Gemini's line, and transcripts without archive.org's.
- Web: `SpeakerSources.tsx`, wording in `stageReporting.ts`. Docs: `batch-jobs-stage-counts.md`.

## CI Status

See the PR's checks. Merged only when all are green.

## Findings

### 🔴 Blocking

None.

### 🟡 Worth fixing

- The first count after a restart takes longer: about 5 seconds more on a quiet machine. The page shows its saved copy while it runs (#3903), and the count is held for ten minutes. #5658 covers the page's speed as a whole.

### 🔵 Nits

- 610 of VidNavigator's 1,025 meetings have no town: we hold neither the video nor a matched archive.org copy. They count in the national row only.
- The step's 24-hour figure can be smaller than Gemini's own, because a meeting Open Publica had already labelled isn't new.

## Neutrality and privacy

VidNavigator's answers name residents. They are kept whole in bronze, with a table comment that says never to serve them as they are. The API reads counts and dates only, and a test checks that no name is in the lines it builds. No model is called and nothing is fetched.

## Verification

- 51 Python tests, 6 of them on a throwaway Postgres; 41 web tests; type check clean.
- The counts run on the local warehouse, read-only. The loader run once there: 1,046 rows, 1,026 with a speaker. The test runs it twice.
- The new block drawn in a browser with the real figures. The whole page needs an admin sign-in and was not opened.
