---
pr: 4323
branch: feat/4312-who-governs-finder
title: "feat(web_app): find who governs you by address, ZIP or location, and never store the address"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: ff4d0be1f733903b82840d524739613a7568f242
verdict: approve
---

# PR Review: feat(web_app): find who governs you by address, ZIP or location, and never store the address

## Summary

Automated review (#648) for PR #4323 on `feat/4312-who-governs-finder`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/governing_body.py`
- `tests/test_api_governing_body_244.py`
- `tests/test_api_governing_body_officials_245.py`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/WhoGovernsPage.test.tsx`
- `web_app/src/pages/WhoGovernsPage.tsx`
- `web_app/src/utils/governingBody.test.ts`
- `web_app/src/utils/governingBody.ts`
- `web_docs/docs/development/governing-bodies.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/legal/privacy-policy.md`

## CI Status

See the PR checks on `ff4d0be1f733`.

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
