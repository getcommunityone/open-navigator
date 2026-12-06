---
pr: 2093
branch: fix/2077-dc-headline-matches-map
title: "fix(stories): the data center headline counts the map's meetings, and the home page maps match the story maps"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 327872f7d7b2d6340fb0860e925d4a3b70c8e4d2
verdict: approve
---

# PR Review: fix(stories): the data center headline counts the map's meetings, and the home page maps match the story maps

## Summary

Automated review (#648) for PR #2093 on `fix/2077-dc-headline-matches-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_caption_facts.py`
- `tests/test_api_topic_caption_facts.py`
- `web_app/e2e/national-map-colors.check.mjs`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/heroPoints.test.ts`
- `web_app/src/utils/heroPoints.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `327872f7d7b2`.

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
