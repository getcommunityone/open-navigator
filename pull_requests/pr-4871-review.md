---
pr: 4871
issue: 4870
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4871 Review: fix(a11y): add select labels, unique keys, and h1 headings

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed).
- **Fabricated data in a served path:** none.
- **Personal data:** none.
- **Destructive data changes:** none.

## Findings

No blocking, major, minor, or nit findings. Every edit is a minimal semantic HTML / accessibility fix (`htmlFor`/`id` on two `<select>` controls, unique composite keys on `CircleMarker`, missing `<h1>` headings, and fixing skipped `h1` → `h3` levels).

## Verification

- `npm run type-check`: passed.
- `npx eslint` on changed files: 0 errors (14 pre-existing `react-refresh/only-export-components` warnings).
- `npx vitest run src/pages/MeetingChat.test.tsx src/pages/Unsubscribe.test.tsx src/pages/ThisWeek.test.tsx`: 3/3 files, 33/33 tests passed.
- Playwright + `@axe-core/playwright` on port `5175`: `/decisions-map` `axe C=0`, `err=0`, `SKIP_H=0`; `/chat`, `/this-week`, `/profile`, `/unsubscribe` all `h1=1`; `/where-towns-stand` `SKIP_H=0`.
