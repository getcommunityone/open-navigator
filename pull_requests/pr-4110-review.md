---
pr: 4110
branch: feat/4086-offered-sign-in
title: "feat(auth): sign-in screens offer only the providers set up on the site"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 3edb9621a64278e6eecdb3d627d93cad877c3888
verdict: approve
---

# PR Review: feat(auth): sign-in screens offer only the providers set up on the site

## Summary

Automated review (#648) for PR #4110 on `feat/4086-offered-sign-in`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/auth.py`
- `packages/hosting/tests/test_dev_site_3843.py`
- `tests/test_auth_providers_4086.py`
- `web_app/src/components/AdminLayout.tsx`
- `web_app/src/components/ClaimProfile.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/PersonalizeFeedModal.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/stance/IsThisYou.tsx`
- `web_app/src/hooks/useOfferedProviders.test.ts`
- `web_app/src/hooks/useOfferedProviders.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/azure-services.md`

## CI Status

See the PR checks on `3edb9621a642`.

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
