---
pr: 4336
branch: fix/4299-passage-speaker-review
title: "fix(api): list a self-introduction speaker request instead of failing the review queue"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 346ad4d79bef45d45406d5cd8998c933a6f3b1bb
verdict: approve
---

# PR Review: fix(api): list a self-introduction speaker request instead of failing the review queue

## Summary

Automated review (#648) for PR #4336 on `fix/4299-passage-speaker-review`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/speaker_claims.py`
- `tests/test_api_speaker_claims_review_1064.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/people-claim-and-privacy.md`

## CI Status

See the PR checks on `346ad4d79bef`.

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
