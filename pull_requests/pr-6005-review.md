---
pr: 6005
branch: fix/6004-topic-check-waiting
title: "fix(dbt): transcripts waiting to be scanned no longer stop the topic nightly (#6004)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: a697c2eec3bfe2d14d463ac66e071b6b9014a2f9
verdict: approve
---

# PR Review: fix(dbt): transcripts waiting to be scanned no longer stop the topic nightly (#6004)

## Summary

Automated review (#648) for PR #6005 on `fix/6004-topic-check-waiting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/tests/assert_keyword_topic_covers_every_source_year.sql`
- `tests/db/test_keyword_topic_incremental_2510.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `a697c2eec3bf`.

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
