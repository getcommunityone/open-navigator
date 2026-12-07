---
pr: 2170
branch: fix/1135-screen-first-person-status
title: "fix(topics): sensitive-topic tiles don't quote a speaker about their own status"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 4d9d6de8bbf9484fe3d7d487b8d658fcadc3d5a1
verdict: approve
---

# PR Review: fix(topics): sensitive-topic tiles don't quote a speaker about their own status

## Summary

Automated review (#648) for PR #2170 on `fix/1135-screen-first-person-status`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/sensitive_topic_evidence.sql`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `dbt_project/tests/assert_topic_transcript_link_no_first_person_status.sql`
- `tests/db/test_topic_link_first_person_status_1135.py`
- `tests/db/test_topic_transcript_link_passages_1915.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `4d9d6de8bbf9`.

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
