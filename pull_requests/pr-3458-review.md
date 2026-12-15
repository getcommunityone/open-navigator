---
pr: 3458
branch: fix/3457-poll-map-red
title: "fix(surveys): the voters-opposed poll map shades in red, not blue"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 170d2aa8a7de247e382c7fcfc803b00f7e797541
verdict: approve
---

# PR Review: fix(surveys): the voters-opposed poll map shades in red, not blue

## Summary

Automated review (#648) for PR #3458 on `fix/3457-poll-map-red`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/SurveyMap.test.tsx`
- `web_app/src/components/stance/SurveyMap.tsx`
- `web_app/src/components/stance/surveyMap.ts`
- `web_docs/docs/development/topic-map-survey-layer.md`

## CI Status

See the PR checks on `170d2aa8a7de`.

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
