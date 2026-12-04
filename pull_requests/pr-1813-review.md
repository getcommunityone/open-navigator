---
pr: 1813
branch: fix/1811-drill-pill-size
title: "fix(home): the drill-down pill is not drawn on a single state's outline, and its size is capped to the map"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: ec9868d4f6c37bb0551e9ade8263831e652d9c39
verdict: approve
---

# PR Review: fix(home): the drill-down pill is not drawn on a single state's outline, and its size is capped to the map

## Summary

Automated review (#648) for PR #1813 on `fix/1811-drill-pill-size`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/utils/mapHoverBadge.test.ts`
- `web_app/src/utils/mapHoverBadge.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `ec9868d4f6c3`.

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
