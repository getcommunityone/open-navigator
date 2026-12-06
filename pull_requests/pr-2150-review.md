---
pr: 2150
branch: fix/2141-single-meeting-tint-key
title: "fix(web_app): maps show a single meeting's side; key splits 'not read' from 'no side'"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 61b31834117667cdd96387cfbe26ec02e14e27cc
verdict: approve
---

# PR Review: fix(web_app): maps show a single meeting's side; key splits 'not read' from 'no side'

## Summary

Automated review (#648) for PR #2150 on `fix/2141-single-meeting-tint-key`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/chart/ChartFrame.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/utils/topicStance.ts`

## CI Status

See the PR checks on `61b318341176`.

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
