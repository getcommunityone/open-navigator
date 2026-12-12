---
pr: 3350
branch: fix/3346-map-shows-disagreement
title: "feat(web_app): the topic map shows disagreement, with side names and a Divided colour (#3346)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 7815bd164e3cf978b648edf92c2597278f3ad614
verdict: approve
---

# PR Review: feat(web_app): the topic map shows disagreement, with side names and a Divided colour (#3346)

## Summary

Automated review (#648) for PR #3350 on `fix/3346-map-shows-disagreement`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/SidesKpiRow.test.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `7815bd164e3c`.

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
