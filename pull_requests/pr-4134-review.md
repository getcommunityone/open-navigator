---
pr: 4134
branch: feat/4130-menu-newsletter
title: "feat(web): the account menu links to the newsletter, alert settings and past newsletters"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 6219c857d766087938e59cf5f065a1193d94ed86
verdict: approve
---

# PR Review: feat(web): the account menu links to the newsletter, alert settings and past newsletters

## Summary

Automated review (#648) for PR #4134 on `feat/4130-menu-newsletter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/pages/ThisWeek.test.tsx`
- `web_app/src/pages/ThisWeek.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `6219c857d766`.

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
