---
pr: 4286
branch: feat/4216-near-my-home
title: "feat(web_app): see what is within a mile of a home address"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 591273d933494df1853011c12bd6c7431c92fdb9
verdict: approve
---

# PR Review: feat(web_app): see what is within a mile of a home address

## Summary

Automated review (#648) for PR #4286 on `feat/4216-near-my-home`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/governing_body.py`
- `api/routes/near_home.py`
- `tests/test_api_near_home_4216.py`
- `web_app/src/App.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/pages/WhoGovernsPage.tsx`
- `web_app/src/pages/reachable.test.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/utils/nearHome.ts`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `591273d93349`.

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
