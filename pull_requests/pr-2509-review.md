---
pr: 2509
branch: fix/1252-finger-tap-no-hover-card
title: "fix(stories): a finger tap on a hover-capable device is a touch on the story maps"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: a79c5f41ed79fa10ac0ac4cd472361a0fcb8034d
verdict: approve
---

# PR Review: fix(stories): a finger tap on a hover-capable device is a touch on the story maps

## Summary

Automated review (#648) for PR #2509 on `fix/1252-finger-tap-no-hover-card`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/hooks/useFingerPress.ts`
- `web_app/src/utils/fingerPress.test.ts`
- `web_app/src/utils/touchOnly.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a79c5f41ed79`.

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
