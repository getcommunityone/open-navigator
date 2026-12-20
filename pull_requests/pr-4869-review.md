---
pr: 4869
issue: 4868
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4869 Review: fix(a11y): fix label-content-name-mismatch on SiteHeader brand link and SidesKpiRow

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed).
- **Fabricated data in a served path:** none.
- **Personal data:** none.
- **Destructive data changes:** none.

## Findings

No blocking, major, minor, or nit findings. The diff is 4 insertions / 4 deletions adding `{' '}` between adjacent flex/block children so `textContent` matches each control's `aria-label` (WCAG 2.5.3 / axe `label-content-name-mismatch`). Existing `#4392` `aria-label="C1, CommunityOne Navigator home"` and visual layout are preserved.

## Verification

- `npm run type-check`: passed.
- `npx eslint` on all 3 changed files (`--max-warnings 0`): passed.
- `npx vitest run` on `SiteHeader.test.tsx`, `SidesKpiRow.test.tsx`, `spokeFilter.test.tsx`, `noTypedInCounts.guard.test.ts`, `reachable.test.tsx`: 5/5 files, 58/58 tests passed.
- Playwright + `@axe-core/playwright` (desktop `1440×900` + mobile `390×844` on port `5174`): `/`, `/jurisdictions`, and `/about` all report `axe(C=0, S=0, M=0)`.
