---
pr: 4581
branch: fix/4567-counts-search-neutral-names
title: "fix(counts): one topic count, a real disputed rule, per-tab search totals and neutral topic names (#4567)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 42bf1cdcdb0d2a78f896e37c96d80af1015fc12a
verdict: approve-with-nits
---

# PR Review: fix(counts): one topic count, a real disputed rule, per-tab search totals and neutral topic names (#4567)

## Summary

Automated review (#648) for PR #4581 on `fix/4567-counts-search-neutral-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decision_browse.py`
- `api/routes/lenses.py`
- `api/routes/topics.py`
- `api/seo.py`
- `pull_requests/pr-4581-review.md`
- `tests/test_api_decision_browse_contested.py`
- `tests/test_api_lenses_money_unavailable.py`
- `tests/test_api_lenses_neutral_4440.py`
- `tests/test_api_topics.py`
- `tests/test_seo.py`
- `web_app/src/App.tsx`
- `web_app/src/components/DecisionCardList.test.tsx`
- `web_app/src/components/DecisionCardList.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/data/seo/story-copy.json`
- `web_app/src/hooks/useMeetingHighlights.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/searchTabState.test.ts`
- `web_app/src/lib/searchTabState.ts`
- `web_app/src/pages/BrowseCauses.tsx`
- `web_app/src/pages/BrowseTopics.tsx`
- `web_app/src/pages/PolicyQuestionsPage.tsx`
- `web_app/src/pages/TopicStory.test.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/utils/decisionSort.ts`
- `web_app/src/utils/homeTopicTiles.ts`
- `web_app/src/utils/hotTopics.test.ts`
- `web_app/src/utils/lensRule.test.ts`
- `web_app/src/utils/lensRule.ts`
- `web_app/src/utils/plainNames.test.ts`
- `web_app/src/utils/plainNames.ts`
- `web_app/src/utils/routeMeta.test.ts`
- `web_app/src/utils/routeMeta.ts`
- `web_app/src/utils/saidCards.ts`
- `web_app/src/utils/storyCaption.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_app/src/utils/storyIndex.test.ts`
- `web_app/src/utils/storyIndex.ts`
- …and 14 more

## CI Status

See the PR checks on `42bf1cdcdb0d`.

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
