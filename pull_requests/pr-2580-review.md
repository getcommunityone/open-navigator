---
pr: 2580
branch: feat/2579-data-request-tracker
title: "feat(admin): track data requests to publishers on an admin page"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 49337a01d633addc4ecfa05bf0f775220de332e3
verdict: approve
---

# PR Review: feat(admin): track data requests to publishers on an admin page

## Summary

Automated review (#648) for PR #2580 on `feat/2579-data-request-tracker`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/data_requests.py`
- `tests/test_api_data_requests.py`
- `web_app/src/App.tsx`
- `web_app/src/api/dataRequests.ts`
- `web_app/src/components/AdminLayout.tsx`
- `web_app/src/pages/DataRequestsAdminPage.tsx`
- `web_app/src/utils/adminPaths.ts`
- `web_app/src/utils/docsLinks.ts`
- `web_docs/docs/development/data-requests.md`
- `web_docs/sidebars.ts`

## CI Status

See the PR checks on `49337a01d633`.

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
