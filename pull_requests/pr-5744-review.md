---
pr: 5744
branch: feat/5702-reels-every-timed-meeting
title: "feat(reels): add Open Publica MP4 topic clips and file player (#5702)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 5fbd0dd33e5a707f603f07c5e93bc43be09d846c
verdict: approve-with-nits
---

# PR Review: feat(reels): add Open Publica MP4 topic clips and file player (#5702)

## Summary

Automated review (#648) for PR #5744 on `feat/5702-reels-every-timed-meeting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/reel_search.py`
- `api/routes/reel_map.py`
- `api/routes/reels.py`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/macros/reel_topic_rules.sql`
- `dbt_project/models/intermediate/_schema_int_reel_topic_clip.yml`
- `dbt_project/models/intermediate/int_reel_topic_clip.sql`
- `dbt_project/models/intermediate/int_topic_busiest_minute.sql`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/reel.sql`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `pull_requests/pr-5744-review.md`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_file_clips_5702.py`
- `tests/test_api_reels_topic_clips_5698.py`
- `tests/test_reel_topic_rules_5698.py`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.tsx`
- `web_app/src/components/reels/ReelStage.fileClip.test.tsx`
- `web_app/src/components/reels/ReelStage.topicClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStill.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/SaidInClip.test.tsx`
- `web_app/src/components/reels/fileReelPlayer.ts`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/components/reels/map/officials.test.tsx`
- `web_app/src/components/reels/map/topicMap.test.tsx`
- `web_app/src/components/reels/reelSwipe.test.tsx`
- `web_app/src/components/reels/wholeMeeting.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.choice.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/utils/meetingTrack.test.ts`
- `web_app/src/utils/officialWeb.test.ts`
- `web_app/src/utils/reelMap.test.ts`
- `web_app/src/utils/reels.test.ts`
- …and 2 more

## CI Status

See the PR checks on `5fbd0dd33e5a`.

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

**approve-with-nits**
