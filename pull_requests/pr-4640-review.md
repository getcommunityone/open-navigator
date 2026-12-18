---
pr: 4640
branch: fix/4620-coming-up-load-error
title: "fix(town): show a load error when Coming up fails"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: cb586372450b17f549d088e71d03bfb33e869cb4
verdict: approve
---

# PR Review: fix(town): show a load error when Coming up fails

## Summary

Automated review (#648) for PR #4640 on `fix/4620-coming-up-load-error`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/hooks/useTownComingUp.test.tsx`
- `web_app/src/hooks/useTownComingUp.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_docs/docs/development/weekly-edition-design.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `cb586372450b`.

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
