---
pr: 5877
branch: feat/5832-schools-in-search
title: "feat(search): a school's name offers the school and opens its district's page (#5832)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 1a2d1dfb2ec888a6c3007832f1e31c170257ec2b
verdict: approve
---

# PR Review: feat(search): a school's name offers the school and opens its district's page (#5832)

## Summary

Automated review (#648) for PR #5877 on `feat/5832-schools-in-search`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/school_lookup.py`
- `dbt_project/models/marts/public_school.sql`
- `pull_requests/assets/5832/desktop.png`
- `pull_requests/assets/5832/phone.png`
- `tests/test_api_school_lookup_5832.py`
- `web_app/src/components/search/NothingFound.test.tsx`
- `web_app/src/components/search/NothingFound.tsx`
- `web_app/src/components/search/SchoolsNamed.test.tsx`
- `web_app/src/components/search/SchoolsNamed.tsx`
- `web_app/src/hooks/useSchoolsNamed.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/utils/schoolLookup.ts`
- `web_docs/docs/development/public-schools.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `1a2d1dfb2ec8`.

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
