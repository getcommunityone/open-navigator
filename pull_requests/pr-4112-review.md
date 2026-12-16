---
pr: 4112
branch: feat/3912-government-claim
title: "feat(api): a government claims its hosted community page through an official's address"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 3ddf46d3b4b5d5c73dae9dd79979468a53795c38
verdict: approve
---

# PR Review: feat(api): a government claims its hosted community page through an official's address

## Summary

Automated review (#648) for PR #4112 on `feat/3912-government-claim`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/community_site_claims.py`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_community_site_claim_3912.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/hosted-community-websites-design.md`

## CI Status

See the PR checks on `3ddf46d3b4b5`.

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
