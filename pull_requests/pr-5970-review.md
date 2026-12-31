---
pr: 5970
branch: feat/5959-curated-viral-reels
title: "feat(reels): curated viral full-segment clips on Reels and Home (#5959)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: c6889c654807645b130bc0259c2ac5e443745b8d
verdict: approve
---

# PR Review: feat(reels): curated viral full-segment clips on Reels and Home (#5959)

## Summary

Automated review (#648) for PR #5970 on `feat/5959-curated-viral-reels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/reel.sql`
- `dbt_project/models/marts/reel_topic.sql`
- `dbt_project/seeds/_schema_curated_viral_reel_seed.yml`
- `dbt_project/seeds/curated_viral_reel_seed.csv`
- `packages/scrapers/src/scrapers/youtube/viral_categories.py`
- `packages/scrapers/tests/test_viral_categories_5959.py`
- `pull_requests/pr-5970-review.md`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_viral_5959.py`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/ReelDetails.tsx`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.topicClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStage.viralClip.test.tsx`
- `web_app/src/components/reels/ReelStill.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/reelSwipe.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/meetingHref.ts`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/development/viral-topic-signals.md`

## CI Status

See the PR checks on `c6889c654807`.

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
