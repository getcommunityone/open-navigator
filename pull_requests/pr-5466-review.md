---
pr: 5466
branch: feat/5463-meeting-places
title: "feat(llm): places, organizations and public figures for every transcript, by census tract"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: github-actions
head_sha: 83d6bb35132d24dbf3f64ad038e1445ac97d480d
verdict: approve
---

# PR Review: feat(llm): places, organizations and public figures for every transcript, by census tract

## Summary

Automated review (#648) for PR #5466 on `feat/5463-meeting-places`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/batch_jobs/meeting_places.py`
- `api/main.py`
- `api/routes/batch_jobs.py`
- `api/routes/places_tract.py`
- `dbt_project/contracts/meeting_entity_mention.odcs.yaml`
- `dbt_project/contracts/meeting_place_tract.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_place_tract.yml`
- `dbt_project/models/marts/meeting_entity_mention.sql`
- `dbt_project/models/marts/meeting_place_tract.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/geocode/backfill_places.py`
- `packages/ingestion/src/ingestion/geocode/census_batch.py`
- `packages/llm/src/llm/mentions/referenced/lines.py`
- `packages/llm/src/llm/mentions/referenced/nightly.py`
- `packages/llm/src/llm/mentions/referenced/pilot.py`
- `packages/llm/src/llm/mentions/referenced/places.py`
- `packages/llm/src/llm/mentions/referenced/prompt.py`
- `packages/llm/src/llm/mentions/referenced/run.py`
- `packages/llm/systemd/meeting-places.service`
- `packages/llm/systemd/meeting-places.timer`
- `packages/llm/tests/test_meeting_places_5463.py`
- `packages/llm/tests/test_meeting_references_4321.py`
- `pull_requests/pr-5466-review.md`
- `tests/test_api_places_tract_5463.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/MeetingPlacesPanel.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/meeting-mentions.md`

## CI Status

See the PR checks on `83d6bb35132d`.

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
