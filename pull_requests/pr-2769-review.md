---
pr: 2769
branch: feat/2766-website-lookup-tool
title: "feat(ingestion): tracked Google lookup for missing government websites"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 10ee782ae2994e1c221723e755e829ef24d91951
verdict: approve
---

# PR Review: feat(ingestion): tracked Google lookup for missing government websites

## Summary

Automated review (#648) for PR #2769 on `feat/2766-website-lookup-tool`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/website_lookup.py`
- `packages/core-lib/src/core_lib/http/__init__.py`
- `packages/ingestion/src/ingestion/website_lookup/__init__.py`
- `packages/ingestion/src/ingestion/website_lookup/batches.py`
- `packages/ingestion/src/ingestion/website_lookup/checking.py`
- `packages/ingestion/src/ingestion/website_lookup/cli.py`
- `packages/ingestion/src/ingestion/website_lookup/store.py`
- `packages/ingestion/src/ingestion/website_lookup/verify.py`
- `packages/ingestion/tests/test_website_lookup.py`
- `pull_requests/pr-2769-review.md`
- `tests/test_api_website_lookup.py`
- `web_app/src/App.tsx`
- `web_app/src/api/websiteLookup.ts`
- `web_app/src/components/AdminLayout.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/WebsiteLookupAdminPage.tsx`
- `web_app/src/utils/adminPaths.ts`
- `web_docs/docs/data-sources/google-website-lookup.md`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `10ee782ae299`.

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
