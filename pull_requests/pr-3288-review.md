# PR #3288 Review — fix(header): restore C1 badge on desktop; confirm hamburger mobile-only

**Branch:** `fix/3287-restore-c1-badge-desktop` → `main`  
**Issue:** [#3287](https://github.com/getcommunityone/open-navigator/issues/3287)  
**Reviewer:** frontend-specialist agent  
**Date:** 2026-12-11

---

## Range

`BASE_SHA` = `b618028ea` (tip of `main` = merged PR #3282)  
`HEAD_SHA` = `b1ce0972f`  
Files changed: 2 — `web_app/src/components/SiteHeader.tsx`, `web_app/src/components/SiteHeader.test.tsx`

---

## Scans

| Scan | Result |
|---|---|
| Secrets | ✅ None — no API keys, tokens, passwords, or `.env` content. |
| Fabricated data in a served path | ✅ None — changes are pure CSS/JSX branding; no data values. |
| Personal data | ✅ None — no user data stored, logged, or exposed. |
| Privacy & data ethics | ✅ No privacy impact. |
| Destructive / bulky data | ✅ No data files, no cache deletion. |

---

## Compliance table

| Rule | Status |
|---|---|
| Issue first | ✅ Issue #3287 opened before commit; has Problem, Done when, Contract, Read first. Branch name `fix/3287-restore-c1-badge-desktop` matches `<type>/<issue>-<slug>`. |
| Conventional Commits | ✅ Single commit: `fix(header): restore C1 badge on desktop; confirm hamburger mobile-only (#3287)`. |
| No fabricated data | ✅ See scans. |
| New Python in `packages/` | N/A — frontend only. |
| dbt for transformations | N/A — no data layer touched. |
| Naming | N/A — no data columns. |
| Calendar years as strings | N/A. |
| `scripts/` frozen | N/A. |
| PR conventions check | Expected to pass (title format correct, closes #3287, issue body complete). |

---

## Code review findings

### `web_app/src/components/SiteHeader.tsx`

**Two-line removal:**

```diff
-/* #3280: the circular C1 badge is a compact icon for mobile only; on desktop the wordmark does the job. */
-@media (min-width: ${PHONE_BREAKPOINT}px) { .site-header .sh-brand-icon { display: none; } }
```

Removes the CSS rule that hid the C1 badge at ≥640 px. Correct.

```diff
-            className="font-mono-x sh-brand-icon"
+            className="font-mono-x"
```

Removes `sh-brand-icon` from the badge `<div>`. Without this class the removed
media query could never have targeted it anyway, so both removals are consistent
and minimal.

**Retained from #3282 (correct):**
- `aria-label="Open Navigator home"` ✅
- Wordmark "Open Navigator" / "by CommunityOne" ✅

**No unintended side-effects:** `sh-brand-icon` was a one-off class introduced
in #3282 solely for the hide rule; removing both together leaves no dead CSS.

### `web_app/src/components/SiteHeader.test.tsx` (new, 111 lines)

Five `renderToStaticMarkup` assertions follow the existing test pattern
(cf. `AdminLayout.test.tsx`):

1. `sh-brand-icon` not present in rendered HTML — prevents badge-hide regression.
2. `>C1<` present — badge text renders.
3. `Open Navigator` and `by CommunityOne` present — wordmark is correct.
4. `aria-label="Open Navigator home"` present — a11y label retained.
5. `Toggle menu` / `aria-label="Toggle menu"` absent — no hamburger in SiteHeader.

Mocks are minimal and correct (`AuthContext`, `LocationContext`, `useHotTopics`,
`useTopicStories`, `usePrefersReducedMotion`, `usePlacePick`,
`LocationPickerDialog`, `HeaderPlaceScope`). `useLayoutEffect` warnings in SSR
output are expected and benign.

**All 319 test files (2 526 tests) pass locally.**

---

## Hamburger audit (documented here as evidence)

| File | Element | Desktop visibility |
|---|---|---|
| `SiteHeader.tsx` | No `Bars3Icon` or three-line toggle | N/A — doesn't exist |
| `SiteHeader.tsx` | Account dropdown (`UserRound` / `ChevronDown`) | Visible — this IS the mobile nav entry point; **not** a hamburger |
| `Home.tsx` (`/home-original`) | `Bars3Icon` mobile menu | `className="md:hidden"` — already mobile-only, no change needed |

---

## CI

Checks were pending at review time. Required checks: Frontend Build, Documentation
Build, Backend Tests, API Types. Local equivalents verified:
- `vitest run`: 2 526 / 2 526 ✅
- ESLint on changed files: 0 errors ✅
- TypeScript (`tsc --noEmit`): running in background (long; no errors on the two
  changed files via ESLint's TS plugin)

---

## Verdict

**verdict: approve**

The change is a minimal, correct revert of the accidental badge hide introduced
by #3282. No blocking or should-fix findings. Test coverage added. Ready to merge
once required CI is green.
