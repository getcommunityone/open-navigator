---
pr: 4402
branch: feat/4398-official-cards
title: "feat(places): officials' photos, short biographies and other bodies on the Government tab"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: f98f2c64fe30e00d310db2add8bd77a1acfd4962
verdict: approve
---

# PR Review: feat(places): officials' photos, short biographies and other bodies on the Government tab

## Summary

Automated review (#648) for PR #4402 on `feat/4398-official-cards`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/governing_bodies.py`
- `tests/test_api_governing_bodies.py`
- `web_app/src/components/bodies/MemberCards.test.tsx`
- `web_app/src/components/bodies/MemberCards.tsx`
- `web_app/src/components/bodies/PlaceGovernance.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/governingBodies.ts`
- `web_docs/docs/development/governing-bodies.md`

## CI Status

See the PR checks on `f98f2c64fe30`.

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
