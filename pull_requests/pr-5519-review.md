---
pr: 5519
branch: fix/5516-mission-strip-under-header
title: "fix(web_app): the nonprofit line sits in a pale strip under the header on Home (#5516)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: baa63cc1f0c7e8be40600920c06954f5cd90a06e
verdict: approve
---

# PR Review: fix(web_app): the nonprofit line sits in a pale strip under the header on Home (#5516)

## Summary

Automated review (#648) for PR #5519 on `fix/5516-mission-strip-under-header`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/MissionStrip.test.tsx`
- `web_app/src/components/MissionStrip.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/pages/DataExplorerMatrixPage.topFocus.test.ts`
- `web_app/src/pages/DataExplorerMatrixPage.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/development/brand-kit.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `baa63cc1f0c7`.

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
