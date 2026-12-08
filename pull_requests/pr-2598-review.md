---
pr: 2598
branch: feat/2595-ga-auth-events
title: "feat(analytics): send GA4 sign_up and login events when a reader registers or signs in"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: b8694bdda0154265ccd174dbfc6a9491953640ab
verdict: approve
---

# PR Review: feat(analytics): send GA4 sign_up and login events when a reader registers or signs in

## Summary

Automated review (#648) for PR #2598 on `feat/2595-ga-auth-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/auth.py`
- `tests/test_oauth_auth_outcome.py`
- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/lib/analytics.test.ts`
- `web_app/src/lib/analytics.ts`
- `web_docs/docs/development/analytics-events.md`

## CI Status

See the PR checks on `b8694bdda015`.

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
