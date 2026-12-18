---
pr: 4627
branch: fix/4582-keyword-scan-batches
title: "fix(dbt): scan keyword topics in batches, newest transcripts first (#4582)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: debb6be10f8943cf59925d5d45ce8ec1948bf95c
verdict: approve
---

# PR Review: fix(dbt): scan keyword topics in batches, newest transcripts first (#4582)

## Summary

Automated review (#648) for PR #4627 on `fix/4582-keyword-scan-batches`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/keyword_scan_batch.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_scan.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `tests/db/test_keyword_topic_incremental_2510.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `debb6be10f89`.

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
