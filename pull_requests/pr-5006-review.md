---
pr: 5006
branch: feat/1323-dc-county-scope
title: "feat(api): data-center story endpoints accept a county scope (#1323)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: a251d4310e876f085d6f49c174a8bcd103db1cc3
verdict: approve
---

# PR Review: feat(api): data-center story endpoints accept a county scope (#1323)

## Summary

Automated review (#648) for PR #5006 on `feat/1323-dc-county-scope`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `api/routes/topic_caption_facts.py`
- `dbt_project/contracts/jurisdiction_county.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_jurisdiction_county.yml`
- `dbt_project/models/marts/jurisdiction_county.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_data_center_county_scope_1323.py`
- `tests/test_api_data_center_job_claims.py`
- `tests/test_api_data_center_meeting_mentions.py`
- `tests/test_api_data_center_positions.py`
- `tests/test_api_data_center_sites.py`
- `tests/test_api_data_center_sites_timeline.py`
- `tests/test_api_topic_caption_facts.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/api/stance.ts`
- `web_app/src/api/topics.ts`
- `web_app/src/components/stance/useStoryData.ts`
- `web_app/src/hooks/useStoryScope.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/countyStep.test.ts`
- `web_app/src/utils/countyStep.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/resolveStoryScope.test.ts`
- `web_app/src/utils/resolveStoryScope.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a251d4310e87`.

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
