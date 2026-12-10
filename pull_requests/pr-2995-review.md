---
pr: 2995
branch: fix/2961-topic-map-comments
title: "feat(topics): public comment for, against and questions per place on topic maps"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 7745c3b2d08675e4f4440a52e17979543ca8e906
verdict: approve
---

# PR Review: feat(topics): public comment for, against and questions per place on topic maps

## Summary

Automated review (#648) for PR #2995 on `fix/2961-topic-map-comments`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_comment.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/int_meeting_comment__flags.sql`
- `dbt_project/models/marts/_schema_meeting_comment.yml`
- `dbt_project/models/marts/_schema_topic_place_comment.yml`
- `dbt_project/models/marts/meeting_comment.sql`
- `dbt_project/models/marts/topic_place_comment.sql`
- `tests/test_api_topic_places.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/MapMeetingKpis.test.tsx`
- `web_app/src/components/home/MapMeetingKpis.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/positionPlaces.test.ts`
- `web_app/src/components/stance/positionPlaces.ts`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `7745c3b2d086`.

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
