---
pr: 3658
branch: perf/3648-keyword-links-detoast-once
title: "perf(dbt): keyword topic and cause links read each transcript from TOAST once"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: fab62ee1eec54e3e34810d2548693409c0fc9274
verdict: approve
---

# PR Review: perf(dbt): keyword topic and cause links read each transcript from TOAST once

## Summary

Automated review (#648) for PR #3658 on `perf/3648-keyword-links-detoast-once`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_cause_phrase.yml`
- `dbt_project/models/intermediate/int_cause_phrase.sql`
- `dbt_project/models/intermediate/int_decision_cause.sql`
- `dbt_project/models/intermediate/int_meeting_cause.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_cause.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `tests/db/test_keyword_topic_incremental_2510.py`

## CI Status

See the PR checks on `fab62ee1eec5`.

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
