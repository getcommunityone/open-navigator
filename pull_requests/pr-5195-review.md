---
pr: 5195
branch: fix/5193-rescan-cleaned-transcripts
title: "fix(topics): take caption stamps out of saved topic quotes"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 53576d89f72778cfe070b697bce3be324f1cfa39
verdict: approve
---

# PR Review: take caption stamps out of saved topic quotes

## Summary

Refs #5193. A post-hook on `topic_transcript_link` removes caption stamps from quotes that were cut before their transcript
was cleaned (#4305). This review was written by the session that wrote the change.

## Evidence

- 1,500 real quotes in a temporary table: 3 of 1,890 parts matched the clean transcript before, 1,886 after.
- 250,437 quotes match the update's filter; finding them took 81 seconds on the local warehouse.
- `tests/db/test_topic_quote_stamps_5193.py` passes, with the tests that render the model, the link sync and the nightly job.

## Checks

- **Verbatim quotes:** only stamps and the white space around them go; no word changes. The result matches the transcript
  readers can open.
- **Wrong text touched:** limited to LocalView transcripts, and only when the served text no longer opens with stamps, so a
  bracketed time in another source stays.
- **Destructive data changes:** updates one text column of a derived table that dbt can rebuild. No row is removed.
- **Protected tables:** none released. `topic_transcript_link` is already built each morning.
- **Severity change:** `assert_event_documents_no_inline_timestamps` becomes an error; its count is 0 and it passed that day.
- **Docs:** `transcript-caption-stamps.md`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. The steps left on #5193 (the speaker rebuild, the logged transcripts, the data center excerpts) need the next morning
build first, so the PR says `Refs`, not `Closes`.

### 🔵 Nit (Minor)

- The filter reads every quote on each build, about a minute a day even when nothing is left to clean.

## Verdict

**approve**
