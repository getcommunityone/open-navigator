---
pr: 1977
branch: feat/1925-video-jurisdiction
title: "feat(data): meetings join governments by video, so topic county lists match the map"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: f1e03837752ed8ab8af23cc3449359e3a5997c1e
verdict: approve
---

# PR Review: feat(data): meetings join governments by video, so topic county lists match the map

## Summary

Automated review (#648) for PR #1977 on `feat/1925-video-jurisdiction`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/contracts/meeting_video_jurisdiction.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_video_jurisdiction.yml`
- `dbt_project/models/marts/meeting_video_jurisdiction.sql`
- `pull_requests/pr-1977-review.md`
- `tests/test_api_topic_meetings_by_place.py`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `f1e03837752e`.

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
