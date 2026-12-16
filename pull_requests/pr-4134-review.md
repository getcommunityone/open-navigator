---
pr: 4134
branch: feat/4130-menu-newsletter
title: "feat(web): the account menu links to the newsletter, alert settings and past newsletters"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude-code
head_sha: 6219c857d766087938e59cf5f065a1193d94ed86
verdict: approve-with-nits
---

# PR Review: feat(web): the account menu links to the newsletter, alert settings and past newsletters

## Summary

The account menu links to the past newsletters and to the email and alert switches, and the signed-out settings page offers sign-in. Read in full by the author agent and opened in a browser signed out, with the archive page and one past newsletter checked against real newsletters for Northport, Alabama. No API or data change. The signed-in menu is covered by a source test, not by a browser check.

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

- Each behaviour change has a test, and the docs page changes in the same pull request.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- On `/this-week/<id>/archive`, picking another town in the header keeps the old place, as it already does on the other `/this-week/<id>` pages.

## Verdict

**approve-with-nits**
