---
pr: 1780
branch: fix/1769-map-key-plain-words
title: "fix(stories): the state map's key, hover line and note are in a reader's words"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: ba3a1db0169116c09f2edd98409a9e43177f94dd
verdict: approve
---

# PR Review: fix(stories): the state map's key, hover line and note are in a reader's words

## Summary

Automated review (#648) for PR #1780 on `fix/1769-map-key-plain-words`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/stateCountsLine.test.ts`
- `web_app/src/components/home/stateCountsLine.ts`
- `web_app/src/components/home/storyColors.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/countyMapWords.test.ts`
- `web_app/src/components/stance/countyMapWords.ts`
- `web_docs/docs/development/chart-title-and-legend-rule.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `ba3a1db01691`.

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
