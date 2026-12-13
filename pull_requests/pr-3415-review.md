---
pr: 3415
branch: fix/3400-sideless-questions
title: "fix(home): a topic question no resident took a side on leaves the Question menu (#3400)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 1a4bff6d4488fffd5cdd18d36d6bdd8826319b13
verdict: approve
---

# PR Review: fix(home): a topic question no resident took a side on leaves the Question menu (#3400)

## Summary

Automated review (#648) for PR #3415 on `fix/3400-sideless-questions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/SidesKpiRow.test.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `1a4bff6d4488`.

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
