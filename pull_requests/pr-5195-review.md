---
pr: 5195
branch: fix/5193-rescan-cleaned-transcripts
title: "fix(topics): take caption stamps out of saved topic quotes"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 30d7192ea7681b65d9d891a192af7cf263738016
verdict: approve
---

# PR Review: fix(topics): take caption stamps out of saved topic quotes

## Summary

Automated review (#648) for PR #5195 on `fix/5193-rescan-cleaned-transcripts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/strip_inline_timestamps.sql`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `dbt_project/tests/assert_event_documents_no_inline_timestamps.sql`
- `dbt_project/tests/assert_topic_evidence_no_inline_timestamps.sql`
- `tests/db/test_topic_quote_stamps_5193.py`
- `web_docs/docs/development/transcript-caption-stamps.md`

## CI Status

See the PR checks on `30d7192ea768`.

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
