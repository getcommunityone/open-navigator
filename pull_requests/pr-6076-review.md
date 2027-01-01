---
pr: 6076
branch: feat/6071-topic-page-decisions
title: "feat(topics): topic pages list every decision on the topic (#6071)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 532b9561e742f644fe6c799f1d5f5ff6ab4b40e0
verdict: approve
---

# PR Review: feat(topics): topic pages list every decision on the topic (#6071)

## Summary

Automated review (#648) for PR #6076 on `feat/6071-topic-page-decisions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_relevance.py`
- `api/routes/topics.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_decision.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_topic_decision.yml`
- `dbt_project/models/marts/topic_decision.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/mcp-server/src/navigator_mcp/help.py`
- `tests/test_api_topic_said.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/explorer/MeetingsBehindMap.test.tsx`
- `web_app/src/components/explorer/MeetingsBehindMap.tsx`
- `web_app/src/components/stance/TopicRecordCards.test.tsx`
- `web_app/src/components/stance/TopicRecordCards.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/screenBoxes.ts`
- `web_docs/docs/development/shared-topic-tables.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `532b9561e742`.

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
