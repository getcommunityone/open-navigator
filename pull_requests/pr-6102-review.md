---
pr: 6102
branch: fix/6100-account-menu-google-first
title: "fix(web_app): Google sign-in at the top of the account menu, no scroll bar (#6100)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: d7f02d193c20ea9244a43d457045f0e8a16bd2bf
verdict: approve
---

# PR Review: fix(web_app): Google sign-in at the top of the account menu, no scroll bar (#6100)

## Summary

Automated review (#648) for PR #6102 on `fix/6100-account-menu-google-first`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-6102-review.md`
- `web_app/CLAUDE.md`
- `web_app/e2e/home-link.check.mjs`
- `web_app/src/components/AccountMenu.test.tsx`
- `web_app/src/components/AccountMenu.tsx`
- `web_app/src/components/SiteHeader.admin.test.ts`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/pages/Settings.saved.test.tsx`
- `web_docs/docs/development/top-navigation-decision.md`

## CI Status

See the PR checks on `d7f02d193c20`.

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
