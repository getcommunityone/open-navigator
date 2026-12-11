---
pr: 3171
branch: fix/3167-place-reading-no-vote-only
title: "fix(dbt): topic_place_reading drops votes on topics with no questions"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 3b02450063404adbc61e85d295d71dd2ee51c81f
verdict: approve
---

# PR Review: fix(dbt): topic_place_reading drops votes on topics with no questions

## Summary

Automated review (#648) for PR #3171 on `fix/3167-place-reading-no-vote-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/topic_place_reading.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/topic_place_reading.sql`
- `tests/db/test_topic_place_reading_question_topics_3167.py`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `3b0245006340`.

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
