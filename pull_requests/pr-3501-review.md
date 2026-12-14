---
pr: 3501
branch: fix/3497-left-column-merge
title: "fix(home): the left column names the question, shows the sides as a bar, and puts So far beside What happens next (#3497)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: b9dc3c986c765cc9a904edb9b8949c623f8a3ae8
verdict: approve
---

# PR Review: fix(home): the left column names the question, shows the sides as a bar, and puts So far beside What happens next (#3497)

## Summary

Automated review (#648) for PR #3501 on `fix/3497-left-column-merge`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/SidesKpiRow.test.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/utils/homeOutcomes.test.ts`
- `web_app/src/utils/homeOutcomes.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `b9dc3c986c76`.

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
