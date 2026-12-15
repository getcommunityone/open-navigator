---
pr: 3690
branch: fix/2644-chain-meeting-count
title: "fix(stories): count the chain's meetings the way the map does (#2644)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 03e16554753f79c8078c5c0b7061389f15a89144
verdict: approve
---

# PR Review: fix(stories): count the chain's meetings the way the map does (#2644)

## Summary

Automated review (#648) for PR #3690 on `fix/2644-chain-meeting-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/OutcomesChain.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicOutcomes.test.ts`
- `web_app/src/utils/topicOutcomes.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `03e16554753f`.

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
