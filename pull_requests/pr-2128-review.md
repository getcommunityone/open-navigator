---
pr: 2128
branch: fix/2123-colour-first-default
title: "fix(topics): maps open on the question that colours the most states, public comments by default"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: efb64f1f1a27bbc3fdc51d904e2645d4e92ba0f2
verdict: approve
---

# PR Review: fix(topics): maps open on the question that colours the most states, public comments by default

## Summary

Automated review (#648) for PR #2128 on `fix/2123-colour-first-default`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_caption_facts.py`
- `api/routes/topics.py`
- `api/topic_readings.py`
- `tests/test_api_topic_readings.py`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/utils/chartInsight.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `efb64f1f1a27`.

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
