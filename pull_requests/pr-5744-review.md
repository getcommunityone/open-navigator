---
pr: 5744
branch: feat/5702-reels-every-timed-meeting
title: "feat(reels): add Open Publica MP4 topic clips and file player (#5702)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: dfc5daac465f254fd956252e9bb79fc4e0303102
verdict: approve
---

# PR Review: feat(reels): add Open Publica MP4 topic clips and file player (#5702)

## Summary

Automated review (#648) for PR #5744 on `feat/5702-reels-every-timed-meeting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_reel_topic_clip.yml`
- `dbt_project/models/intermediate/int_reel_topic_clip.sql`
- `dbt_project/models/intermediate/int_topic_busiest_minute.sql`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/reel.sql`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_topic_clips_5698.py`
- `tests/test_reel_topic_rules_5698.py`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.test.tsx`
- `web_app/src/components/reels/FileReelPlayer.tsx`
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
- `web_app/src/components/reels/wholeMeeting.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.choice.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/utils/meetingTrack.test.ts`
- `web_app/src/utils/officialWeb.test.ts`
- `web_app/src/utils/reelMap.test.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `dfc5daac465f`.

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
