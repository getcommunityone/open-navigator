---
pr: 2142
branch: fix/2133-split-title-question-menu
title: "fix(topics): home tabs never carry another topic's question; full question labels; split titles name the question"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 8d5cf7fc4638438681512e2b9701e66e0382b5a1
verdict: approve
---

# PR Review: fix(topics): home tabs never carry another topic's question; full question labels; split titles name the question

## Summary

Automated review (#648) for PR #2142 on `fix/2133-split-title-question-menu`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/QuestionMenu.tsx`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_app/src/utils/topicPositions.ts`

## CI Status

See the PR checks on `8d5cf7fc4638`.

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
