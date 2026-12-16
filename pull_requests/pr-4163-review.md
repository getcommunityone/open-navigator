---
pr: 4163
branch: feat/3912-from-government
title: "feat(api): a verified claimant adds the government's own links and description, shown as From [government]"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 25c7e6d2523b6e7fad71e473cb4d53e9c00eede3
verdict: approve
---

# PR Review: feat(api): a verified claimant adds the government's own links and description, shown as From [government]

## Summary

Automated review (#648) for PR #4163 on `feat/3912-from-government`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `api/data_version.py`
- `api/models.py`
- `api/routes/community_site_claims.py`
- `api/routes/community_sites.py`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_community_site_statement_3912.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/communitySites.ts`
- `web_app/src/pages/CommunitySite.test.tsx`
- `web_app/src/pages/CommunitySite.tsx`
- `web_docs/docs/development/hosted-community-websites-design.md`

## CI Status

See the PR checks on `25c7e6d2523b`.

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
