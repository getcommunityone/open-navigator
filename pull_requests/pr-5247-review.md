---
pr: 5247
branch: fix/5193-rescan-cleaned
title: "fix(topics): scan a transcript again when its text was cleaned (#5193)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 536afbaa487f74c9c73d8dd0a9b296b5d2d87a6b
verdict: approve
---

# PR Review: fix(topics): scan a transcript again when its text was cleaned (#5193)

## Summary

Automated review (#648) for PR #5247 on `fix/5193-rescan-cleaned`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/keyword_scan_batch.sql`
- `dbt_project/macros/keyword_topic_sync.sql`
- `dbt_project/models/intermediate/_schema_int_transcript_keyword_scan.yml`
- `dbt_project/models/intermediate/int_transcript_keyword_scan.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `dbt_project/tests/assert_keyword_scan_covers_every_transcript.sql`
- `tests/db/test_keyword_topic_incremental_2510.py`
- `web_docs/docs/development/incremental-nightly-build.md`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `536afbaa487f`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
