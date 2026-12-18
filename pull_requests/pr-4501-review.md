---
pr: 4501
branch: fix/3500-non-youtube-popup-frames
title: "fix(web_app): map popup still for non-YouTube meetings (#3500)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 843935ebd290a32819a8c8bf10f169bbceece6fb
verdict: approve
---

# PR Review: fix(web_app): map popup still for non-YouTube meetings (#3500)

## Summary

Automated review (#648) for PR #4501 on `fix/3500-non-youtube-popup-frames`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_story_map_quotes.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/topicStateQuotes.test.ts`
- `web_app/src/utils/topicStateQuotes.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `843935ebd290`.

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
