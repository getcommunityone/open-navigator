---
pr: 5132
branch: feat/2970-bronze-meeting-audio
title: "feat(audio): record each stored meeting audio in bronze.bronze_meeting_audio"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(audio): record each stored meeting audio in bronze.bronze_meeting_audio

## Summary
Adds the `bronze.bronze_meeting_audio` tracking table (PK source, source_id) and has the existing downloader upsert a `stored` row after each verified upload. One bug was found in review and fixed on the branch: Open Publica ids (`openpublica:<id>`) would have been recorded as `youtube`; they now get their own source, with a test. Tests (39) and ruff pass. No download, Azure write or migration was run.

## Scope of Change
- Files changed: 4 (+~115 / -0)
- Areas touched: packages (scrapers, hosting migration), web_docs
- Range reviewed: `origin/main..HEAD`

## CI Status
Required checks read before merge (see PR).

## Scans (secrets, fabricated data, personal data, destructive data changes)
All four clean: no credentials, no served-path numbers, no personal data, no deletions.

## Strengths
- Idempotent upsert, DDL created on demand, docs updated in the same PR, test for each behaviour.

## Findings
- 🔴 none remaining. (Fixed: wrong `source` for Open Publica ids.)

## Nits
- 🔵 `duration_seconds` and `meeting_id` are not filled yet; failed downloads are not recorded with `status='failed'`. Tracked on #2970.
