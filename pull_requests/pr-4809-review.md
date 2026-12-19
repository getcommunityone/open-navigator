---
pr: 4809
branch: feat/4768-partners-page
title: "feat(partners): add /partners page and partner_api_key endpoint"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 81c3d4bc050b64c2f514e2ae2c20720d6f5dd64d
verdict: approve
---

# PR Review: feat(partners): add /partners page and partner_api_key endpoint

## Summary

Automated review (#648) for PR #4809 on `feat/4768-partners-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/partners.py`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_partners_4768.py`
- `web_app/src/App.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/lib/api.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/needsAuth.test.ts`
- `web_app/src/lib/pageClose.test.ts`
- `web_app/src/lib/pageClose.ts`
- `web_app/src/pages/PartnersPage.test.tsx`
- `web_app/src/pages/PartnersPage.tsx`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `81c3d4bc050b`.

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
