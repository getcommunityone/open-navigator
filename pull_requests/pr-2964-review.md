---
pr: 2964
branch: fix/2952-county-meetings-with-sides
title: "fix(map): counties with meetings but no side shade by meetings, even when another county took a side"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: d7ae95d0e79612d5a298100d6de44a8051b390ca
verdict: approve
---

# PR Review: fix(map): counties with meetings but no side shade by meetings, even when another county took a side

## Summary

Automated review (#648) for PR #2964 on `fix/2952-county-meetings-with-sides`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/shapeMeasure.test.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/countyMapKey.ts`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `d7ae95d0e796`.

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
