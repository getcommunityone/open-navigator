---
pr: 1963
branch: fix/1915-topic-transcript-link-passages
title: "fix(data): stop double-stemming tsquery in topic_transcript_link evidence passages"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 477e574afc6e17cdeaacf5b2bd5d2df8a843eb1f
verdict: approve
---

# PR Review: fix(data): stop double-stemming tsquery in topic_transcript_link evidence passages

## Summary

Automated review (#648) for PR #1963 on `fix/1915-topic-transcript-link-passages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/topic_transcript_link.sql`
- `tests/db/test_topic_transcript_link_passages_1915.py`

## CI Status

See the PR checks on `477e574afc6e`.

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
