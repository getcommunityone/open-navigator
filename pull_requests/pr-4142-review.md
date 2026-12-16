---
pr: 4142
branch: fix/4137-search-last
title: "fix(home): search goes to the bottom, so the page scrolls in the header's order"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude-code
head_sha: e6225818b0491ff7707cae84aeae246a97d5ce3d
verdict: approve-with-nits
---

# PR Review: fix(home): search goes to the bottom, so the page scrolls in the header's order

## Summary

The search section moves whole to the end of the home page, so scrolling follows the header's order. Read in full by the author agent and opened in a browser at 1280 px and at phone width: Data stories, Your town, How it works, Impact, then Search, and `/#search` still scrolls to it. No API or data change.

## Scope of Change

- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `e6225818b049`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- A source test fixes the section order, and the guide page changes in the same pull request.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The diff looks large because a whole section moved. Only its bottom padding changed (6px to 64px).

## Verdict

**approve-with-nits**
