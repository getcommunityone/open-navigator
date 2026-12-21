---
pr: 5021
branch: fix/5020-ordinance-detail-links
title: "fix(legislation): link ordinances to /ordinances/:id with plain summary and bottom source link (#5020)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 6071e92340de55a3e46797b9adcf87bb0b7045f1
verdict: approve
---

# PR Review: fix(legislation): link ordinances to /ordinances/:id with plain summary and bottom source link (#5020)

## Summary

Automated review (#648) for PR #5021 on `fix/5020-ordinance-detail-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/legislation.py`
- `tests/test_api_legislation.py`
- `web_app/src/pages/OrdinanceDetail.test.tsx`
- `web_app/src/pages/OrdinanceDetail.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/pages/town/town.test.tsx`

## CI Status

See the PR checks on `6071e92340de`.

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
