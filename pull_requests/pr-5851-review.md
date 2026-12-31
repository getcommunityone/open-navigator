---
pr: 5851
branch: fix/5785-reels-hide-missing-youtube
title: "fix(reels): hide YouTube clips whose video is gone on card, strip, and served list (#5785)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: e18e3d15b75f9eb6194fed6604256ae21dec34c8
verdict: approve
---

# PR Review: fix(reels): hide YouTube clips whose video is gone on card, strip, and served list (#5785)

## Summary

Automated review (#648) for PR #5851 on `fix/5785-reels-hide-missing-youtube`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/reel.sql`
- `dbt_project/models/staging/_schema_stg_youtube__video_gone.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_youtube__video_gone.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `packages/scrapers/src/scrapers/youtube/check_reel_thumbnails.py`
- `packages/scrapers/tests/test_check_reel_thumbnails_5785.py`
- `pull_requests/pr-5851-review.md`
- `tests/db/test_reel_video_check_5785.py`
- `tests/test_dbt_cte_commas_5785.py`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/missingStill.test.tsx`
- `web_app/src/components/reels/missingStill.ts`
- `web_app/src/pages/ReelsPage.tsx`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `e18e3d15b75f`.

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
