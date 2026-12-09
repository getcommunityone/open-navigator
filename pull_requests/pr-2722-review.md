---
pr: 2722
branch: feat/2709-job-centers-map
title: "feat(jobs): American Job Centers on the jobs and workforce map"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 16122403c5690165ecbd6f1f14c431266867bc51
verdict: approve
---

# PR Review: feat(jobs): American Job Centers on the jobs and workforce map

## Summary

Automated review (#648) for PR #2722 on `feat/2709-job-centers-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/job_resources.py`
- `dbt_project/contracts/job_resource.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_job_resource.yml`
- `dbt_project/models/marts/job_resource.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/careeronestop/_schema_stg_careeronestop.yml`
- `dbt_project/models/staging/careeronestop/stg_careeronestop__job_center.sql`
- `packages/ingestion/src/ingestion/careeronestop/__init__.py`
- `packages/ingestion/src/ingestion/careeronestop/job_resources.py`
- `packages/ingestion/src/ingestion/geocode/backfill_job_resources.py`
- `packages/ingestion/src/ingestion/geocode/nominatim.py`
- `packages/ingestion/tests/test_careeronestop_job_resources.py`
- `packages/ingestion/tests/test_geocode_job_resources.py`
- `packages/ingestion/tests/test_geocode_nominatim.py`
- `pull_requests/pr-2722-review.md`
- `tests/test_api_job_resource_points.py`
- `web_app/src/api/jobResources.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteCreditLine.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/jobsLayer.test.tsx`
- `web_app/src/components/stance/mapLayer.test.ts`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/components/stance/topicSites.test.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/data-sources/job-resources.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `16122403c569`.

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
