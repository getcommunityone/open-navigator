---
pr: 1568
branch: fix/1566-no-header-hamburger
title: "fix(web): drop the header hamburger; links on the right and place toggle on phones"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 053f275b17a59800dfffb512241bd20d32eb26c1
verdict: approve
---

# PR Review: fix(web): drop the header hamburger; links on the right and place toggle on phones

## Summary

Automated review (#648) for PR #1568 on `fix/1566-no-header-hamburger`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/home-link.check.mjs`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/development/site-header-ground-news.md`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/guides/data-stories.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `053f275b17a5`.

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
