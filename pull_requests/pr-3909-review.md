---
pr: 3909
branch: feat/2945-free-medicine-panel
title: "feat(web_app): free medicine panel on the Access to health care story"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 0bbfe819c65af9bfb4d47dbb615ef7d0fa286bf4
verdict: request-changes
---

# PR Review: feat(web_app): free medicine panel on the Access to health care story

## Summary

Automated review (#648) for PR #3909 on `feat/2945-free-medicine-panel`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/freeMedicine.ts`
- `web_app/src/components/stance/FreeMedicinePanel.test.tsx`
- `web_app/src/components/stance/FreeMedicinePanel.tsx`
- `web_app/src/components/stance/NextStepsPanel.tsx`
- `web_app/src/utils/freeMedicine.ts`
- `web_docs/docs/development/company-funding.md`

## CI Status

See the PR checks on `0bbfe819c65a`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible hard-coded financial figure in a served path (No Fabricated Data).

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
