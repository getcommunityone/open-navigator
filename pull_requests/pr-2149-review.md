---
pr: 2149
branch: fix/2134-map-colour-rule
title: "fix(stories): one colour rule for every question, states split by their share of each side, and headlines that name the action"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: ff6f8b42d886c61cfafc64b0302aafe1a58a68a9
verdict: approve
---

# PR Review: fix(stories): one colour rule for every question, states split by their share of each side, and headlines that name the action

## Summary

Automated review (#648) for PR #2149 on `fix/2134-map-colour-rule`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2149-review.md`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/utils/propositionColor.test.ts`
- `web_app/src/utils/propositionColor.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_app/src/utils/topicPositions.ts`
- `web_app/src/utils/topicStance.ts`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `ff6f8b42d886`.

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
