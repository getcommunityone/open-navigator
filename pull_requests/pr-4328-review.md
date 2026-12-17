---
pr: 4328
branch: fix/4324-place-links-front-page
title: "fix(search): a place's name opens its front page, not its Meetings tab"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 4266ea87debafebb1e82f6a51ace2e4c75f6d802
verdict: approve
---

# PR Review: fix(search): a place's name opens its front page, not its Meetings tab

## Summary

Automated review (#648) for PR #4328 on `fix/4324-place-links-front-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/follows.py`
- `api/routes/search_postgres.py`
- `tests/test_api_jurisdiction_hit_url_646.py`
- `tests/test_follows_routes.py`
- `web_app/src/components/bodies/PlaceGovernance.test.tsx`
- `web_app/src/components/bodies/PlaceGovernance.tsx`
- `web_app/src/pages/BodyDetail.tsx`
- `web_app/src/pages/JurisdictionsSearch.tsx`
- `web_app/src/pages/WhoGovernsPage.test.tsx`
- `web_app/src/utils/governingBody.test.ts`
- `web_app/src/utils/governingBody.ts`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `4266ea87deba`.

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
