---
pr: 5129
branch: feat/3035-incremental-comment-flags
title: "feat(dbt): make the comment flags model incremental by recording (#3035)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator
head_sha: 77a49308f
verdict: approve-with-nits
---

# PR Review: feat(dbt): make the comment flags model incremental by recording (#3035)

## Summary
Turns `int_meeting_comment__flags` from a full-rebuild table into an incremental model (`delete+insert`, keyed on `video_id`). Each run re-flags only recordings that have a comment row loaded after the newest `loaded_at` already in the table, so a re-split replaces a video's comments whole. `full_run` forces a full pass after a seed change. It adds a `loaded_at` column and updates the model docs and the coverage page. `dbt parse` and `compile` pass. The model was not rebuilt, so the first build is left to the owner. Uses `Refs #3035`, because the other items stay open. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 3 (+33 / -5)
- Areas touched: dbt_project, web_docs
- Range reviewed: origin/main..HEAD

## CI Status
Read at merge time with `gh pr checks`.

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. No served-path numbers and no personal data. `comment_text` stays in the private intermediate model. No data deleted. The only deletes are dbt's own per-video swap on the next run.

## Strengths
- Whole-recording replacement avoids stale rows after a re-split.
- Downstream joins (`meeting_comment`, `meeting_speaker_turn`, `topic_place_comment` and others) select named columns, and the added column breaks none of them.
- The seed-change caveat is documented in the model and on the coverage page.

## Findings
None blocking.

## Nits
- The incremental branch could not be compiled locally: the existing relation is a plain table, so dbt treats the first run as a full build. It was checked by reading the SQL.
- A video whose comment rows are removed from bronze is not removed here until a `full_run`.
- No test covers the incremental path. A dbt unit test for it would need the warehouse.
