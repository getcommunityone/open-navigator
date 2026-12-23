---
pr: 5141
branch: feat/2970-bronze-meeting-diarization
title: "feat(audio): add bronze.bronze_meeting_diarization and a loader for speaker turns"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(audio): add bronze.bronze_meeting_diarization and a loader for speaker turns

## Summary
Adds migration 141 (`bronze.bronze_meeting_diarization`, PK source, source_id, turn_index, matching the #2970 contract) and `llm.gpu.diarization_bronze`, which turns a `.diarized.json` into turn rows. The CLI only counts unless `--apply`. Transcript text is dropped, and speaker labels are model labels, not names. 3 tests and ruff pass. No GPU, download, Azure write or migration was run. Refs #2970, which stays open for the other items.

## Scope of Change
- Files changed: 5 (+~140 / -0)
- Areas touched: packages (llm), hosting migration, web_docs
- Range reviewed: `origin/main..HEAD`

## CI Status
Required checks read before merge (see PR).

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean: no credentials, no served-path numbers, no private person data (labels only, no text), no deletions. Bronze only, not served.

## Strengths
- Pure functions tested; idempotent upsert; docs updated in the same PR.

## Findings
- 🔴 none. 🟡 none.

## Nits
- 🔵 Migration is not applied by the CLI; the table must exist before `--apply` (same pattern as the audio table, which creates itself). Creating it on demand would be friendlier.
- 🔵 `DATABASE_URL` is the only connection source.
