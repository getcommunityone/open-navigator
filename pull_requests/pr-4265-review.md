---
pr: 4265
branch: feat/4253-action-counts
title: "feat(analytics): count actions shown and pressed, and say who a donation went to"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: df7091077539e71e63a721f75a4f16d5a82baf43
verdict: approve
---

# PR Review: feat(analytics): count actions shown and pressed, and say who a donation went to

## Summary

Automated review (#648) for PR #4265 on `feat/4253-action-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/donations.py`
- `packages/hosting/src/hosting/analytics/key_events.py`
- `packages/hosting/tests/test_ga_key_events_4101.py`
- `pull_requests/pr-4265-review.md`
- `tests/test_api_donations.py`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/actions/RecordActions.test.tsx`
- `web_app/src/components/actions/RecordActions.tsx`
- `web_app/src/lib/actionReach.ts`
- `web_app/src/lib/analytics.test.ts`
- `web_app/src/lib/analytics.ts`
- `web_docs/docs/development/analytics-events.md`

## CI Status

See the PR checks on `df7091077539`.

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
