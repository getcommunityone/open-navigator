---
pr: 2435
branch: fix/2411-bubble-overlap
title: "fix(maps): town bubbles no longer overlap in dense clusters (#2411)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 53494cbdc06c8b0fe0cd5ea0a553f309ac1d7ba8
verdict: approve
---

# PR Review: fix(maps): town bubbles no longer overlap in dense clusters (#2411)

## Summary

Automated review (#648) for PR #2435 on `fix/2411-bubble-overlap`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2435-review.md`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/utils/bubbleNudge.test.ts`
- `web_app/src/utils/bubbleNudge.ts`
- `web_app/tools/design-lab/screens-2411/al-cities-desktop.png`
- `web_app/tools/design-lab/screens-2411/al-cities-phone.png`
- `web_app/tools/design-lab/screens-2411/story-al-desktop.png`
- `web_app/tools/design-lab/screens-2411/story-al-phone.png`
- `web_app/tools/design-lab/screens-2411/wa-cities-desktop.png`
- `web_app/tools/design-lab/screens-2411/wa-cities-phone.png`
- `web_app/tools/design-lab/shoot-2411.cjs`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `53494cbdc06c`.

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
