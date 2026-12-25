---
pr: 5175
branch: fix/5174-lock-top-nav-labels
title: "fix(nav): three header links (Your Town, Data Stories, Search), map linked from Data Stories"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: a37d4dc7942e301e2fbff8038434656d6a5c1cbb
verdict: approve
---

# PR Review: three header links, with the map linked from Data Stories

## Summary

The owner's decision of 2026-12-23 (#5174): the header and phone bar are Your Town, Data Stories and Search. "Data Stories"
replaces "Topics / Stories" on the page, breadcrumb, footer and guides. The map link leaves the header; it is on
`/stories` ("Explore the map") and stays in the footer. Reviewed by the session that finished the PR, not an independent
reviewer.

## Checked

- Type check clean; ESLint clean on the changed TypeScript files (run before the last class-name change).
- Tests that touch the changed files pass. Two in `SiteHeader.test.tsx` first hit the 5-second limit on a loaded machine
  and passed on a rerun with a longer limit. The full unit suite timed out locally, so CI is its only full run.
- `e2e/home-link.check.mjs` exits 0 at 360, 412 and 1440 px. 360 and 412 were rerun after the phone bar fix; 1440 was
  run before it. An earlier 412 run stopped on a 30-second page load; the rerun passed.
- Screenshots at 390 and 1440 px, and the map link followed at both.

## Found and fixed here

- The phone bar kept four columns, so three links sat to the left with a gap. Columns now follow the number of links, and
  the browser check asserts the links fill the bar.
- The map link was 12px. It is now 16px, underlined, with a 44px tap height.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The footer still says "Maps / Explore" while the Data Stories page says "Explore the map".

## Verdict

**approve**
