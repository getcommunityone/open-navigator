---
pr: 4654
branch: feat/4636-topic-document-link
title: "feat(topics): link curated topics to meeting minutes and agendas"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: b3f23b294dd8675918c1eedccd0fc2569b64a7d3
verdict: approve
---

# PR Review: feat(topics): link curated topics to meeting minutes and agendas

## Summary

Automated review (#648) for PR #4654 on `feat/4636-topic-document-link`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_document_link.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_topic_document_link.yml`
- `dbt_project/models/marts/topic_document_link.sql`
- `dbt_project/tests/assert_topic_document_link_no_first_person_status.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_topic_meetings_by_place.py`
- `web_app/src/api/topics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownTopicMoments.test.tsx`
- `web_app/src/pages/town/TownTopicMoments.tsx`
- `web_app/src/utils/townTopicMoments.ts`
- `web_docs/docs/development/parks-and-animal-shelter-topics.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `b3f23b294dd8`.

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
