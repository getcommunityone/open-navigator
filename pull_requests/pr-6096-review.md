---
pr: 6096
branch: feat/6095-next-other-side
title: "feat(reels): Next plays the other side of the same decision (#6095)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 8a5e3c922f1dc9c972db0816719a4542bf8c9352
verdict: approve
---

# PR Review: feat(reels): Next plays the other side of the same decision (#6095)

## Summary

Automated review (#648) for PR #6096 on `feat/6095-next-other-side`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/contracts/reel_still.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/_schema_reel_still.yml`
- `dbt_project/models/marts/reel.sql`
- `dbt_project/models/marts/reel_still.sql`
- `dbt_project/models/marts/reel_topic.sql`
- `dbt_project/seeds/_schema_curated_side_reel_seed.yml`
- `dbt_project/seeds/curated_side_reel_seed.csv`
- `packages/hosting/src/hosting/warm_api.py`
- `packages/ingestion/src/ingestion/meetings/reel_stills.py`
- `packages/ingestion/tests/test_reel_stills_6055.py`
- `tests/db/test_reel_embed_blocked_6010.py`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_side_6095.py`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/ClipEnd.tsx`
- `web_app/src/components/reels/ReelDetails.tsx`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.topicClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStill.tsx`
- `web_app/src/components/reels/ReelSwipe.tsx`
- `web_app/src/components/reels/clipStill.ts`
- `web_app/src/components/reels/reelSwipe.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.sides.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `8a5e3c922f1d`.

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
