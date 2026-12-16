---
pr: 3943
branch: perf/3925-slow-model-spill
title: "perf(dbt): more sort memory for event_documents and meeting_passage_speaker"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Claude Code (local session)
head_sha: 9833d89e9352b277e6cb60fb9de89a9330c81941
verdict: approve
---

# PR Review: more sort memory for event_documents and meeting_passage_speaker

## Summary

Two slow models, `event_documents` and `meeting_passage_speaker`, now set `work_mem` to 128 MB and turn JIT off for
their own transaction, as `int_transcript_keyword_topic` already does. Columns, grain and rows are unchanged.

The first version also added a fallback to `int_transcript_keyword_topic` that ran a full scan whenever the scan log was
empty. This review found that it would make runs slower, so it was removed before merging. This file replaces two earlier
reviews that approved it.

## Finding fixed before merge

- **Should fix, fixed:** the empty scan-log fallback rested on a wrong cause.
  - `changed_topics` already skips a topic when its saved links carry the current `topic_keyword_hash`, even if the scan
    log is empty. An empty log does not make every topic look changed.
  - The two legs split the transcripts at `scanned_through`, so no transcript is scanned twice.
  - The fallback would have forced a full scan of every transcript in a case where the model now scans only new ones.

## Findings

- 🔴 Blocking: none.
- 🟡 Should fix: none open.
- 🔵 Nits: none.

## Scans

Secrets, fabricated data, personal data and destructive data changes: clean. The change is two sets of `SET LOCAL` hooks
and one docs row.

## Checks

- `dbt compile` on the three models, after merging `main`: succeeded.
- The models were not built, so the time saved is **not measured**. The docs row says so.
- Memory: 128 MB applies to each sort or hash join, only in these two models' transactions. The server setting stays 32 MB.
- CI was still queued when this was written. Merge only when the required checks pass.

## Repo rules

Issue first (#3925), Conventional Commits, dbt for transformations, docs in the same pull request: pass.

## Verdict

approve.
