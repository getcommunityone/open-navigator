---
pr: 4727
branch: feat/3244-obituary-directory-pages
title: "feat(web): obituary directory, notice page with reuse drawer, and open-data page"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: db7b56a54b24af9bd80dbad782759245f3266d70
verdict: approve
---

# PR Review: feat(web): obituary directory, notice page with reuse drawer, and open-data page

## Summary

Automated review (#648) for PR #4727 on `feat/3244-obituary-directory-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/App.tsx`
- `web_app/src/api/obituaries.ts`
- `web_app/src/pages/ObituaryDirectoryPage.tsx`
- `web_app/src/pages/ObituaryNoticePage.tsx`
- `web_app/src/pages/ObituaryOpenDataPage.tsx`
- `web_app/src/pages/ObituaryPages.test.tsx`
- `web_app/src/pages/ObituarySubmitPage.tsx`
- `web_app/src/pages/reachable.test.tsx`
- `web_docs/docs/development/obituary-module.md`

## CI Status

See the PR checks on `db7b56a54b24`.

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
