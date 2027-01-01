---
pr: 6062
branch: feat/6055-reel-stills-and-cards
title: "feat(reels): pictures for clips on a city's own portal, and cards in the look of our reels (#6055)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 73aff7b3341f2178325b2a30853762a3d9843eb2
verdict: approve
---

# PR Review: feat(reels): pictures for clips on a city's own portal, and cards in the look of our reels (#6055)

## Summary

Automated review (#648) for PR #6062 on `feat/6055-reel-stills-and-cards`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_reel_still_table.sql`
- `dbt_project/models/marts/_schema_reel_still.yml`
- `dbt_project/models/marts/reel_still.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/platform_nightly.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_platform_nightly_5725.py`
- `packages/ingestion/src/ingestion/meetings/reel_stills.py`
- `packages/ingestion/src/ingestion/meetings/thumbnails.py`
- `packages/ingestion/tests/test_reel_stills_6055.py`
- `tests/test_api_reel_stills_6055.py`
- `web_app/src/components/reels/ReelStage.fileClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStill.tsx`
- `web_app/src/components/reels/ReelSwipe.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/clipStill.ts`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/meeting-platform-readers.md`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `73aff7b3341f`.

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
