---
pr: 1910
branch: fix/1759-scroller-stale-screens
title: "fix(stories): the scroller re-reads its screens when one is swapped for another"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 9cc2260e0d4c41afa6101731a38212fc690a5dc1
verdict: approve
---

# PR Review: fix(stories): the scroller re-reads its screens when one is swapped for another

## Summary

Automated review (#648) for PR #1910 on `fix/1759-scroller-stale-screens`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/useActs.test.ts`
- `web_app/src/components/stance/useActs.ts`
- `web_app/src/components/stance/useStoryScreens.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9cc2260e0d4c`.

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
