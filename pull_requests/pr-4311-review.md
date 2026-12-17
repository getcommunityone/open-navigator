---
pr: 4311
branch: fix/4305-inline-timestamps
title: "fix(dbt): take LocalView's caption stamps out of transcript text"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: caption stamps in transcripts

## Summary

LocalView's "[0:04:18]" stamps no longer reach the text that search, topics and quotes read. Bronze is unchanged.

## What was checked

- **Scans.** No secrets, invented data, personal data or deletions in the diff.
- **One rule.** The macro and the Python helper are compared in a test. Only a text whose first 256 characters hold a stamp is
  touched; "7:30 p.m." and "[7:30 p.m.]" stay.
- **A normal build is unchanged.** Without `strip_timestamps_batch`, neither incremental model selects any extra row.
- **Batch order.** `event_documents` only takes a row once `events_text_search` holds its clean text, so a row can't be
  rewritten with stamps again.
- **Speaker names.** Found while reviewing and fixed here: introductions store a character position, and a position from the
  other version of the text would name the wrong speaker. The extractor now follows the served text, with a test.
- **Real data.** A phrase the stored text missed (Nashville, 2019-07-16) is found with the rule applied.

## Findings

### Blocking

None.

### Nits

- The models are compiled, not built: the warehouse was busy with a rebuild. The first batch is the real test, so start small.
- Introductions must be read again for rewritten videos before `meeting_passage_speaker` is rebuilt. That order is in the docs
  page, not enforced by code.
- The new data test warns until the old rows are rewritten, then should become an error.
