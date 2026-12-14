---
pr: 3517
branch: feat/3514-weekly-edition-pages
title: "feat(editions): /api/editions routes and the This week pages"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 8d6925bf1502fd9d69fe5c44bf2619ea3f62de38
verdict: approve
---

# PR Review: feat(editions): /api/editions routes and the This week pages

## Summary

Automated review (#648) for PR #3517 on `feat/3514-weekly-edition-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/editions.py`
- `pull_requests/pr-3517-review.md`
- `tests/test_api_editions.py`
- `web_app/src/App.tsx`
- `web_app/src/api/editions.ts`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `8d6925bf1502`.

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
