---
pr: 2795
branch: feat/2794-lookup-skip-covered
title: "feat(ingestion): website lookup leaves out places that already have a website"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 6e48af1640d230739059280394190f6a8f0d4f23
verdict: approve
---

# PR Review: feat(ingestion): website lookup leaves out places that already have a website

## Summary

Automated review (#648) for PR #2795 on `feat/2794-lookup-skip-covered`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/website_lookup.py`
- `packages/ingestion/src/ingestion/website_lookup/store.py`
- `packages/ingestion/tests/test_website_lookup.py`
- `tests/test_api_website_lookup.py`
- `web_app/src/api/websiteLookup.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/WebsiteLookupAdminPage.tsx`

## CI Status

See the PR checks on `6e48af1640d2`.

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
