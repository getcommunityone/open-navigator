---
pr: 4551
branch: feat/4225-town-public-safety
title: "feat(town): Public Safety tab lists a place's fire, EMS and police stations (#4225)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 141be43cf8f5291f70b2c2b991d8ef33aa1fb3d9
verdict: approve
---

# PR Review: feat(town): Public Safety tab lists a place's fire, EMS and police stations (#4225)

## Summary

Automated review (#648) for PR #4551 on `feat/4225-town-public-safety`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/place_public_safety.py`
- `tests/test_api_place_public_safety_4225.py`
- `web_app/src/App.tsx`
- `web_app/src/api/placePublicSafety.ts`
- `web_app/src/hooks/usePlacePublicSafety.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/TownPublicSafety.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `141be43cf8f5`.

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
