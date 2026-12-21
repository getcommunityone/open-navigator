---
pr: 5011
branch: fix/5010-town-tabs-mobile-pager
title: "fix(town): replace mobile town-tabs scrollbar with a pager (#5010)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: agent
head_sha: ccd8141ab
verdict: approve
---

# PR Review: fix(town): replace mobile town-tabs scrollbar with a pager (#5010)

## Summary

Minimal, focused change in `web_app/src/pages/town/TownLayout.tsx` replacing the visible horizontal scrollbar on mobile town section tabs with accessible left/right pager chevron buttons (`Previous sections` / `Next sections`).

## Scope of Change

- `web_app/src/pages/town/TownLayout.tsx`

## CI Status

Local verification passed:
- `vitest run src/pages/town/town.test.tsx src/hooks/useScrollEdges.test.tsx` (56/56 passed)
- `tsc --noEmit` (exit 0)
- `eslint src/pages/town/TownLayout.tsx` (exit 0)
- Mobile Playwright screenshots verified at 390×844 (no scrollbar, prev/next buttons appear only when overflowing, smooth paging works).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data / personal data / destructive changes: none
- Nonprofit neutrality rules: not affected (navigation control only)

## Strengths

- Keeps `useScrollEdges` and the `index.css` fade rules intact so existing tests continue to pass without churn.
- Desktop layout (`sm:` and up) is completely unchanged.
- Accessible button labels (`Previous sections`, `Next sections`), `focus-visible` outline, and 44px tall hit targets (`h-11`).
- Matches `.page-bg` (`#fafaf9`) instead of hardcoded white.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🟢 Nits (Minor)

- Consider adding a dedicated unit/E2E test for clicking `town-tabs-next` / `town-tabs-prev` on a narrow viewport.
