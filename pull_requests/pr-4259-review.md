---
pr: 4259
branch: fix/4258-address-not-kept
title: "fix(privacy): drop a typed address once it has found the place"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 98c644f4e71c0e51108cb4707e537fbf24d37e19
verdict: approve
---

# PR Review: fix(privacy): drop a typed address once it has found the place

## Summary

Automated review (#648) for PR #4259 on `fix/4258-address-not-kept`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/telemetry.py`
- `packages/core-lib/src/core_lib/redact.py`
- `packages/core-lib/tests/test_redact.py`
- `tests/test_unsubscribe_routes.py`
- `web_app/src/components/AddressLookup.tsx`
- `web_app/src/contexts/LocationContext.tsx`
- `web_app/src/contexts/savedPlace.test.ts`
- `web_app/src/contexts/savedPlace.ts`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `98c644f4e71c`.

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
