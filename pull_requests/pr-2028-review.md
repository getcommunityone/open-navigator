---
pr: 2028
branch: fix/1543-search-drawer-scope
title: "fix(search): preserve live Search query and scope when opening header filters during route transition"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(search): preserve live Search query and scope when opening header filters during route transition

## Summary

This PR diagnoses and fixes #1543, where clicking the header sliders icon immediately after submitting a search from Home could strip `q=` at desktop widths. Because React Router v7 wraps navigations in `React.startTransition`, `window.location` updates synchronously to `/search?q=...` while Home's `<SiteHeader>` still holds `location.pathname === '/'` for a frame. A pure helper `searchFiltersTarget()` in `web_app/src/utils/navActive.ts` now computes both the `<Link>` fallback props and the `onNavClick` navigation target from live `window.location` and `window.history.state?.usr`, preserving `q=`, all active Search filters, and `fromHome: true`. All review findings (should-fix and nits) were addressed in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 3 (excluding this review file)
- Areas touched: web_app
- Range reviewed: `63a70d25..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data / privacy & data ethics (#1080):** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Directly addresses the root cause (drawer navigation during React Router's `startTransition`, not Search URL normalization), backed by captured before/after URLs on issue #1543.
- Preserves `fromHome: true` from `window.history.state?.usr` (and Home origin) during Home → Search transitions without leaking departing non-Search `routerState`.
- Shares `searchFiltersTarget()` between the `<Link>` props (for modified/middle clicks) and the `onNavClick` handler (for plain left clicks), keeping trailing-slash normalization and state guards consistent.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (resolved in follow-up commit)
- Updated `searchFiltersTarget()` to preserve `fromHome` and live `window.history.state?.usr` when transitioning into `/search` instead of spreading the departing route's `routerState`.

### 🔵 Nits (resolved in follow-up commit)
- Removed duplicated `<Link>` prop logic in `SiteHeader.tsx` by reusing `filtersLink = searchFiltersTarget(...)`.
- Documented the `MemoryRouter` fallback trade-off in `searchFiltersTarget()`'s JSDoc and added `/search/` trailing-slash unit tests.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1543-search-drawer-scope`, `Closes #1543`, issue #1543 has all 4 sections and captured before/after URLs |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | Matches issue #1543 Contract |
| Docs | Pass | `web_docs/docs/development/site-header-ground-news.md` already documents this behavior |
| Tests | Pass | Vitest (11/11), ESLint (`--max-warnings 0`), `tsc --noEmit`, and Playwright `e2e/home-link.check.mjs` (`all ok` at 360/412/1440px) |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green on the latest commit.
