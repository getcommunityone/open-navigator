---
pr: 2076
branch: fix/2068-drill-zoom-glitches
title: "fix(stories): the story maps appear whole, and a county click no longer leaves the map faded"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: c80f68b2eadc03275a848ddb0e29f7b6403803f7
verdict: approve
---

# PR Review: fix(stories): the story maps appear whole, and a county click no longer leaves the map faded

## Summary

Automated review (#648) for PR #2076 on `fix/2068-drill-zoom-glitches`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/drill-zoom.check.mjs`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `c80f68b2eadc`.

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
