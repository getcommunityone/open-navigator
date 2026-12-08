---
pr: 2434
branch: fix/2433-shape-map-scope-city
title: "fix(home): mark the reader's town on the state shape map (#2433)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 28d37bdac37d9bf75ccf4e4e923c4f588f5d89c7
verdict: approve
---

# PR Review: fix(home): mark the reader's town on the state shape map (#2433)

## Summary

Automated review (#648) for PR #2434 on `fix/2433-shape-map-scope-city`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/scopeMark.test.ts`
- `web_app/src/components/home/scopeMark.ts`
- `web_app/tools/design-lab/screens-2433/al-birmingham-desktop.png`
- `web_app/tools/design-lab/screens-2433/al-birmingham-phone.png`
- `web_app/tools/design-lab/screens-2433/al-tuscaloosa-desktop.png`
- `web_app/tools/design-lab/screens-2433/al-tuscaloosa-phone.png`
- `web_app/tools/design-lab/shoot-2433.cjs`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `28d37bdac37d`.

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
