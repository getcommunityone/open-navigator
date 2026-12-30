---
pr: 5703
branch: feat/5698-reels-topic-clips
title: "feat(reels): thousands of clips by topic, from the minute each topic is said most (#5698)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 567ef787e0cec39aa440846b4d67ed543ad8e35a
verdict: approve-with-nits
---

# PR Review: feat(reels): thousands of clips by topic, from the minute each topic is said most (#5698)

## Summary

Automated review (#648) for PR #5703 on `feat/5698-reels-topic-clips`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/reel_search.py`
- `api/routes/reel_map.py`
- `api/routes/reels.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/reel.odcs.yaml`
- `dbt_project/contracts/reel_topic.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/macros/reel_topic_rules.sql`
- `dbt_project/models/intermediate/_schema_int_reel_topic_clip.yml`
- `dbt_project/models/intermediate/int_reel_topic_clip.sql`
- `dbt_project/models/intermediate/int_topic_busiest_minute.sql`
- `dbt_project/models/marts/_schema_reel.yml`
- `dbt_project/models/marts/reel.sql`
- `dbt_project/models/marts/reel_topic.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `tests/test_api_reel_map_5525.py`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_choice_5589.py`
- `tests/test_api_reels_topic_clips_5698.py`
- `tests/test_reel_topic_rules_5698.py`
- `web_app/src/api/reelMap.ts`
- `web_app/src/api/reels.ts`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/reels/FromThisMeeting.tsx`
- `web_app/src/components/reels/MeetingPanel.tsx`
- `web_app/src/components/reels/ReelDetails.tsx`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.topicClip.test.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/SaidInClip.test.tsx`
- `web_app/src/components/reels/map/AllTowns.tsx`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/officials.test.tsx`
- `web_app/src/components/reels/map/topicMap.test.tsx`
- `web_app/src/components/reels/useMeetingMap.ts`
- …and 16 more

## CI Status

See the PR checks on `567ef787e0ce`.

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
