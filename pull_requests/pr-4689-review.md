---
pr: 4689
branch: feat/3064-audio-url-player
title: "feat(ui): play archive.org audio_url when YouTube is absent (#3064)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 9a837fd3557cf8e1d59aaa7b0cb11fb99baf9ac5
verdict: approve
---

# PR Review: feat(ui): play archive.org audio_url when YouTube is absent (#3064)

## Summary

Automated review (#648) for PR #4689 on `feat/3064-audio-url-player`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/topics.ts`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/quoteCardUtils.test.ts`
- `web_app/src/components/stance/quoteCardUtils.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicStateQuotes.test.ts`
- `web_app/src/utils/topicStateQuotes.ts`
- `web_docs/docs/development/speaker-names-from-self-introductions.md`

## CI Status

See the PR checks on `9a837fd3557c`.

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
