---
pr: 4164
branch: feat/1064-claim-review-api
title: "feat(people): admin API to review speaker claims for the moderator screen"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: cf48ca15c86baf2c0a9a4a088d3e7800913f9dc8
verdict: approve
---

# PR Review: feat(people): admin API to review speaker claims for the moderator screen

## Summary

Automated review (#648) for PR #4164 on `feat/1064-claim-review-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/speaker_claims.py`
- `tests/test_api_speaker_claims_review_1064.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/Corrections.test.tsx`
- `web_app/src/pages/Corrections.tsx`
- `web_docs/docs/development/people-claim-and-privacy.md`

## CI Status

See the PR checks on `cf48ca15c86b`.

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
