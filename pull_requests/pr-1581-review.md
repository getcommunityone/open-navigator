---
pr: 1581
branch: fix/1577-oauth-state-retry
title: "fix(auth): recover from an expired mobile sign-in"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 2a4ef8b3d734e66d15d73c7772049ed03bd56019
verdict: approve
---

# PR Review: fix(auth): recover from an expired mobile sign-in

## Summary

Automated review (#648) for PR #1581 on `fix/1577-oauth-state-retry`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/auth.py`
- `tests/test_oauth_state_retry.py`
- `web_app/src/components/AuthErrorBanner.tsx`
- `web_app/src/components/Layout.tsx`
- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `2a4ef8b3d734`.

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
