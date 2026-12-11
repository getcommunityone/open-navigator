---
pr: 3205
branch: feat/3195-compare-layers
title: "feat(home): Compare menu back on the home topic maps: public comments, official votes, officials vs. public, survey (#3195)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 7ce84918fb2d73b422a2c3cbdaaf963e9384c118
verdict: approve
---

# PR Review: feat(home): Compare menu back on the home topic maps: public comments, official votes, officials vs. public, survey (#3195)

## Summary

Automated review (#648) for PR #3205 on `feat/3195-compare-layers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/VoteCard.tsx`
- `web_app/src/components/home/compareLayers.test.ts`
- `web_app/src/components/home/compareLayers.ts`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/topicMapProps.test.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/ReadsLayerMenu.tsx`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `7ce84918fb2d`.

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
