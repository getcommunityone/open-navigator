---
pr: 3921
branch: feat/2754-community-site-page
title: "feat(api): hosted community site route and page for places with no website"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: e7e3cad17399add11f0d536b6e9463f1a5f44be2
verdict: approve
---

# PR Review: feat(api): hosted community site route and page for places with no website

## Summary

Automated review (#648) for PR #3921 on `feat/2754-community-site-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/community_sites.py`
- `tests/test_api_community_sites_2754.py`
- `web_app/src/App.tsx`
- `web_app/src/lib/communitySites.ts`
- `web_app/src/lib/pageClose.ts`
- `web_app/src/pages/CommunitySite.test.tsx`
- `web_app/src/pages/CommunitySite.tsx`
- `web_docs/docs/development/hosted-community-websites-design.md`

## CI Status

See the PR checks on `e7e3cad17399`.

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
