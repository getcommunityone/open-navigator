---
pr: 5115
branch: feat/4316-organization-claim
title: "feat(organizations): an organization can claim, correct or add to its page"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: a19f017a0f581e58c63483d3a0b3e687c2d493ad
verdict: approve
---

# PR Review: feat(organizations): an organization can claim, correct or add to its page

## Summary

Automated review (#648) for PR #5115 on `feat/4316-organization-claim`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/organization_claims.py`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_organization_claims.py`
- `web_app/src/api/organizationClaims.ts`
- `web_app/src/components/ClaimOrganization.tsx`
- `web_app/src/components/FromOrganization.tsx`
- `web_app/src/pages/OrganizationPage.tsx`
- `web_docs/docs/development/people-claim-and-privacy.md`

## CI Status

See the PR checks on `a19f017a0f58`.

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
