---
pr: 5472
branch: feat/5432-reels-clips-endpoint
title: "feat(reels): serve decision clips from /api/reels and switch the Reels page to them (#5432)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: github-actions
head_sha: 5396c9cf8ccab9c00e41c43771e7c54774cfa79c
verdict: approve
---

# PR Review: feat(reels): serve decision clips from /api/reels and switch the Reels page to them (#5432)

## Summary

Automated review (#648) for PR #5472 on `feat/5432-reels-clips-endpoint`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/reels.py`
- `dbt_project/contracts/decision_clip.odcs.yaml`
- `dbt_project/contracts/decision_clip_topic.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/decision_clip_minor_filters.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_decision_clip.yml`
- `dbt_project/models/marts/decision_clip.sql`
- `dbt_project/models/marts/decision_clip_topic.sql`
- `dbt_project/tests/assert_decision_clip_is_safe_to_play_5432.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-5472-review.md`
- `tests/test_api_reels_5432.py`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/reelTopics.ts`
- `web_app/src/components/reels/useReels.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `5396c9cf8cca`.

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
