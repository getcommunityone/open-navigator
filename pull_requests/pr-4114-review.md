---
pr: 4114
branch: feat/237-ordinance-local-legislation
title: "feat(core): the ordinance page and API read local_legislation"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 751341110124d0fd0e6e9f2d8c45be785ca0ec96
verdict: approve
---

# PR Review: feat(core): the ordinance page and API read local_legislation

## Summary

Automated review (#648) for PR #4114 on `feat/237-ordinance-local-legislation`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/ordinances.py`
- `tests/test_api_ordinance_detail_237.py`
- `web_app/src/api/ordinances.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/OrdinanceDetail.test.tsx`
- `web_app/src/pages/OrdinanceDetail.tsx`
- `web_docs/docs/development/ordinance-schema.md`

## CI Status

See the PR checks on `751341110124`.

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
