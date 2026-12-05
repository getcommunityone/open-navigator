---
pr: 1888
branch: feat/1807-wider-votes
title: "feat(api): caption facts send a broader scope's recorded votes, so a town shows the same title as its state"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: db78bc7d96feb42b1e1eff9ad60e44bcb661d7d8
verdict: approve
---

# PR Review: feat(api): caption facts send a broader scope's recorded votes, so a town shows the same title as its state

## Summary

Automated review (#648) for PR #1888 on `feat/1807-wider-votes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_caption_facts.py`
- `tests/test_api_topic_caption_facts.py`
- `web_app/src/api/topics.ts`
- `web_app/src/utils/stanceEvidence.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionStrong.test.ts`
- `web_docs/docs/development/story-captions.md`

## CI Status

See the PR checks on `db78bc7d96fe`.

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
