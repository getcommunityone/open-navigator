---
pr: 2735
branch: fix/2727-quote-start-times
title: "fix(api): quote pickers select and prefer start_seconds, every card starts the video at the quote"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: f6358a8c647860e0127c2730d5115e5c628ff135
verdict: approve
---

# PR Review: fix(api): quote pickers select and prefer start_seconds, every card starts the video at the quote

## Summary

Automated review (#648) for PR #2735 on `fix/2727-quote-start-times`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_topic_quote_start_seconds_2727.py`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/countyPassage.test.ts`
- `web_app/src/components/home/countyPassage.ts`
- `web_docs/docs/development/quote-start-times.md`

## CI Status

See the PR checks on `f6358a8c6478`.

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
