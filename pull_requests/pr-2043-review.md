---
pr: 2043
branch: feat/2038-map-compare
title: "feat(stories): a Compare menu on the topic maps, with a Public vs. Voting Officials divergence view"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 0bf4ecc6866f61a94f80ad557bf70278b9327293
verdict: approve
---

# PR Review: feat(stories): a Compare menu on the topic maps, with a Public vs. Voting Officials divergence view

## Summary

Automated review (#648) for PR #2043 on `feat/2038-map-compare`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `api/topic_readings.py`
- `tests/test_api_topic_divergence.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/NotCheckedPattern.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/CompareMenu.test.tsx`
- `web_app/src/components/stance/CompareMenu.tsx`
- `web_app/src/components/stance/ReadingScope.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicStance.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `0bf4ecc6866f`.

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
