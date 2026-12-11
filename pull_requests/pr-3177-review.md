---
pr: 3177
branch: fix/3176-one-meeting-count
title: "fix(home): the map's \u24d8 names the card's meeting count, never a second total (#3176)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: ed6e4ff2eda12cc113564ea382409c51d947e576
verdict: approve
---

# PR Review: fix(home): the map's ⓘ names the card's meeting count, never a second total (#3176)

## Summary

Automated review (#648) for PR #3177 on `fix/3176-one-meeting-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `ed6e4ff2eda1`.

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
