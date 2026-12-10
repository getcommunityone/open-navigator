---
pr: 3004
branch: fix/3002-same-name-speakers
title: "fix(speakers): count two people with the same \"First L.\" as two"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 99c3237ae56e9596083ce7f646ce289f6e38818a
verdict: approve
---

# PR Review: fix(speakers): count two people with the same "First L." as two

## Summary

Automated review (#648) for PR #3004 on `fix/3002-same-name-speakers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topics.py`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/int_meeting_comment__turns.sql`
- `dbt_project/models/marts/_schema_meeting_comment.yml`
- `dbt_project/models/marts/meeting_comment.sql`
- `tests/test_api_topic_said.py`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `99c3237ae56e`.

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
