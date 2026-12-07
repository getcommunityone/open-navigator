---
pr: 2244
branch: feat/2235-flock-local-groups
title: "feat(stories): local groups organizing against Flock cameras on the license-plate story"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 5000a31806b19cbdb9619a754c29903b580505b9
verdict: approve
---

# PR Review: feat(stories): local groups organizing against Flock cameras on the license-plate story

## Summary

Automated review (#648) for PR #2244 on `feat/2235-flock-local-groups`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/topic_local_groups.py`
- `dbt_project/contracts/alpr_local_group.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_alpr_local_group.yml`
- `dbt_project/models/marts/alpr_local_group.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/deflock/_schema_stg_deflock.yml`
- `dbt_project/models/staging/deflock/stg_deflock__group.sql`
- `packages/ingestion/src/ingestion/deflock/groups.py`
- `packages/ingestion/tests/fixtures/deflock/groups.html`
- `packages/ingestion/tests/test_deflock_groups.py`
- `tests/test_api_topic_local_groups.py`
- `web_app/src/api/topicLocalGroups.ts`
- `web_app/src/components/stance/LocalGroupsPanel.css`
- `web_app/src/components/stance/LocalGroupsPanel.tsx`
- `web_app/src/hooks/useTopicLocalGroups.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicLocalGroups.test.ts`
- `web_app/src/utils/topicLocalGroups.ts`
- `web_app/src/utils/topicStoryScreens.test.ts`
- `web_app/src/utils/topicStoryScreens.ts`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/deflock-local-groups.md`

## CI Status

See the PR checks on `5000a31806b1`.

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
