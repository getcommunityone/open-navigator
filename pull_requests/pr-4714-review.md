---
pr: 4714
branch: feat/2982-topic-openpublica-comments
title: "feat(topics): include Open Publica public comments in topic_place_comment (#2982)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: a9b4ce5780b3b075ef3b07c529246339d9220957
verdict: approve
---

# PR Review: feat(topics): include Open Publica public comments in topic_place_comment (#2982)

## Summary

Automated review (#648) for PR #4714 on `feat/2982-topic-openpublica-comments`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/contracts/topic_place_comment.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_openpublica_comment.yml`
- `dbt_project/models/marts/_schema_topic_place_comment.yml`
- `dbt_project/models/marts/topic_openpublica_comment.sql`
- `dbt_project/models/marts/topic_place_comment.sql`
- `tests/test_api_topic_places.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `a9b4ce5780b3`.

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
