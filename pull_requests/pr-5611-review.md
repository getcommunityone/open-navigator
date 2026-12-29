---
pr: 5611
branch: feat/5589-reels-choice-stays
title: "feat(reels): a topic, town, state or search stays on until the reader clears it (#5589)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 1b80e82229043bd404d6561a7fc16d6df7d73f97
verdict: approve
---

# PR Review: feat(reels): a topic, town, state or search stays on until the reader clears it (#5589)

## Summary

Automated review (#648) for PR #5611 on `feat/5589-reels-choice-stays`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/reel_search.py`
- `api/routes/reels.py`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_choice_5589.py`
- `tests/test_privacy_redaction_api.py`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/PlayAll.tsx`
- `web_app/src/components/reels/ReelFilterBar.tsx`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelsEnd.tsx`
- `web_app/src/components/reels/map/AllTowns.tsx`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/TownsMap.tsx`
- `web_app/src/components/reels/map/mapColors.ts`
- `web_app/src/components/reels/map/topicMap.test.tsx`
- `web_app/src/components/reels/useReels.ts`
- `web_app/src/hooks/stickyRewrite.test.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.choice.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/reelChoice.test.ts`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reelMap.test.ts`
- `web_app/src/utils/reelMap.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `1b80e8222904`.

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
