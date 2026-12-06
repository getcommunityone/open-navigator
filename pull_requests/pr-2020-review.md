---
pr: 2020
branch: fix/1567-home-topic-pill-360px
title: "fix(web): keep right-clipped header topic pills fully in view after switching at 360px"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(web): keep right-clipped header topic pills fully in view after switching at 360px

## Summary

This PR fixes #1567, where switching to a right-clipped topic pill in `SiteHeader` at 360px left the newly selected pill clipped off-screen because `.sh-trend-scroll` uses `scroll-snap-type: x proximity` with `scroll-snap-align: start` on each `.sh-pill`, snapping small right-edge scroll deltas back to an earlier pill's snap point. In `revealSelected`, any clipped pill (`pill.left < viewport.left || pill.right > viewport.right`) now scrolls directly to its own start snap point via `Math.floor(pill.left - viewport.left)`, and `currentTopic` is included alongside `rowPills` in the `useLayoutEffect` dependency array. Both minor nits from the initial rubric review were addressed. Verdict: **approve**.

## Scope of Change
- Files changed: 2 (+31 / -4, excluding this review file)
- Areas touched: web_app
- Range reviewed: `dcdc8941..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data / privacy & data ethics (#1080):** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Fixes the CSS scroll-snap root cause cleanly inside `SiteHeader`'s existing `revealSelected` effect with no new exported names, matching issue #1567's Contract.
- Uses `Math.floor(pill.left - viewport.left)` for both left- and right-clipped pills, avoiding subpixel left-edge clipping, avoiding `ResizeObserver` oscillation even for overwide pills, and clamping cleanly at `maxScroll` for trailing pills.
- Includes `currentTopic` in `[rowPills, currentTopic]` so `revealSelected` re-runs on every topic switch.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits (resolved in follow-up commit)
- Simplified `revealSelected` to align any clipped pill (`pill.left < viewport.left || pill.right > viewport.right`) to `Math.floor(pill.left - viewport.left)` so even an overwide pill stays idempotent on resize.
- Tightened `SiteHeader.revealSelected.test.ts` and switched it to `new URL('./SiteHeader.tsx', import.meta.url)`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1567-home-topic-pill-360px`, `Closes #1567`, issue #1567 has Problem / Done when / Contract / Read first |
| Conventional Commits | Pass | Conventional Commit messages with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean |
| Naming | Pass | No new names, matching issue #1567 Contract |
| Docs | Pass | `web_docs/docs/development/site-header-ground-news.md` already documents this behavior |
| Tests | Pass | Vitest regression test + Playwright verification across all 14 pills at 360/412/1440px |

## Verdict
**`approve`** — Ready to merge once required CI checks finish green on the latest commit.
