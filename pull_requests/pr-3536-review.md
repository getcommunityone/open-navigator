---
pr: 3536
branch: fix/3534-flock-against-red
title: "fix(map): against Flock and license plate readers draws red"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 8c06b3b803b752eeeefdbc9593ace8598be8507c
verdict: approve
---

# PR Review: fix(map): against Flock and license plate readers draws red

## Summary

Automated review (#648) for PR #3536 on `fix/3534-flock-against-red`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/topic_readings.py`
- `web_app/src/components/home/sideRowWords.test.ts`
- `web_app/src/utils/allQuestionsWords.ts`
- `web_app/src/utils/propositionColor.test.ts`
- `web_app/src/utils/propositionColor.ts`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `8c06b3b803b7`.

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
