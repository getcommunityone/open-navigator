---
pr: 4777
branch: fix/4773-heading-sr-dedup
title: "fix(a11y): keep interactive controls out of hero and story headings (#4773)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 2bc6a1191282dee536bc5be8343b6aadbc6ddb0f
verdict: approve
---

# PR Review: fix(a11y): keep interactive controls out of hero and story headings (#4773)

## Summary

Automated review (#648) for PR #4777 on `fix/4773-heading-sr-dedup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeStoryTitle.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/TopicSelect.test.tsx`
- `web_app/src/components/story/SentenceHeading.test.tsx`
- `web_app/src/components/story/SentenceHeading.tsx`
- `web_app/src/utils/heroTitle.test.ts`

## CI Status

See the PR checks on `2bc6a1191282`.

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
