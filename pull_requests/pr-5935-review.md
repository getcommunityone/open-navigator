---
pr: 5935
branch: fix/5934-mayors-on-town-pages
title: "fix(api): show mayors from the Conference of Mayors on town pages (#5934)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 5319a92d85f4c385ad63f5df0552bb9f17e05bab
verdict: approve
---

# PR Review: fix(api): show mayors from the Conference of Mayors on town pages (#5934)

## Summary

Automated review (#648) for PR #5935 on `fix/5934-mayors-on-town-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/official_contacts.py`
- `pull_requests/pr-5935-review.md`
- `tests/test_api_official_contacts.py`
- `web_app/src/api/officialContacts.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `5319a92d85f4`.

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
