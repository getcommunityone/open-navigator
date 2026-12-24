---
pr: 5220
branch: feat/2733-openpublica-start-times
title: "feat(dbt): start Open Publica quotes where the topic is said"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: bea555537b25a73d3a9d2c08700701aebc7ffbe2
verdict: approve
---

# PR Review: feat(dbt): start Open Publica quotes where the topic is said

## Summary

Automated review (#648) for PR #5220 on `feat/2733-openpublica-start-times`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/recut_openpublica_start_seconds.sql`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `tests/db/test_openpublica_start_seconds_2733.py`
- `tests/db/test_topic_link_first_person_status_1135.py`
- `tests/db/test_topic_transcript_link_passages_1915.py`
- `web_docs/docs/data-sources/openpublica.md`
- `web_docs/docs/development/quote-start-times.md`

## CI Status

See the PR checks on `bea555537b25`.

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
