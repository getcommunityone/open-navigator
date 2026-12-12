---
pr: 3407
branch: fix/3406-map-first-paint
title: "fix(home): a map draws its outline and county lines first, and the topic read routes keep their answer a minute"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: c4141fbcb166f22d51f9b97a15525141d4998ed5
verdict: approve
---

# PR Review: fix(home): a map draws its outline and county lines first, and the topic read routes keep their answer a minute

## Summary

Automated review (#648) for PR #3407 on `fix/3406-map-first-paint`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_outcomes.py`
- `api/routes/topic_question_readings.py`
- `api/ttl_cache.py`
- `pull_requests/pr-3407-review.md`
- `tests/test_api_topic_outcomes.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/MapSkeleton.css`
- `web_app/src/components/stance/MapSkeleton.test.tsx`
- `web_app/src/components/stance/MapSkeleton.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `c4141fbcb166`.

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
