---
pr: 3378
branch: fix/1776-topic-count-phrases
title: "fix(topics): the story's \u24d8 lists the phrases a meeting's transcript must use to count (#1776)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 6295b52c9befffe707d21a0483f175edb91c2ee5
verdict: approve
---

# PR Review: fix(topics): the story's ⓘ lists the phrases a meeting's transcript must use to count (#1776)

## Summary

Automated review (#648) for PR #3378 on `fix/1776-topic-count-phrases`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_caption_facts.py`
- `tests/test_api_topic_caption_facts.py`
- `web_app/src/api/topics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/storyCaption.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_docs/docs/development/story-captions.md`

## CI Status

See the PR checks on `6295b52c9bef`.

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
