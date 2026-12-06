---
pr: 2037
branch: fix/672-profile-menu-data-explorer
title: "fix(web): show Data explorer in a separated profile menu section with active highlight"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 24ee2c3ce25b361314c82a134af1a37e348d0dbc
verdict: approve
---

# PR Review: fix(web): show Data explorer in a separated profile menu section with active highlight

## Summary

Automated review (#648) for PR #2037 on `fix/672-profile-menu-data-explorer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/utils/navActive.test.ts`
- `web_app/src/utils/navActive.ts`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `24ee2c3ce25b`.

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
