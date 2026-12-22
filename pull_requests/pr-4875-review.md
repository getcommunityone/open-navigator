---
pr: 4875
issue: 4874
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4875 Review: fix(a11y): fix chip names, map rail label, and legend contrast

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed).
- **Fabricated data in a served path:** none.
- **Personal data:** none.
- **Destructive data changes:** none.

## Findings

No blocking, major, minor, or nit findings. Every edit is a minimal accessibility fix (`sr-only` expanded label with `relative` containment in `TrendingTermsRow.tsx`, accessible color tokens in `CensusMetricBrowserPanel.tsx` and `CensusMapLegends.tsx`, matching `aria-label` in `CensusMapLeftRail.tsx` and `BrowseAllTopics.tsx`).

## Verification

- `npm run type-check`: passed.
- `npx eslint` on changed files (`--max-warnings 0`): 0 errors, 0 warnings.
- `npx vitest run src/utils/trendingTerms.test.ts`: 5/5 passed.
- Playwright + `@axe-core/playwright` on port `5177`:
  - `/data-explorer/map/us/2024/median_household_income`: `axe(C=0, S=0, M=0)` on desktop and mobile.
  - `/browse-topics/all`: `ovf=0`, `S=29/28` → `S=8/8` (remaining 8 are SVG `DumbbellRows` `<g role="link">` rows).
