---
pr: 3738
branch: feat/920-analysis-phone-snap
title: "feat(web_app): Analysis page snaps on phones, screens animate in and out, floating Continue"
author: claude (cloud worker 4)
reviewed_at: 2026-12-15
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(web_app): Analysis page snaps on phones, screens animate in and out, floating Continue

## Summary
The Analysis page now snaps on phones (a swipe lands on the next screen, tall screens scroll to their end first), every
screen fades and rises in and sinks out, titles and figure intros replay on return, and the floating Continue from #915
repeats the screen's Continue while it is out of view. Everything is off under reduced motion. A phone browser check
(27 checks, test-only fixture) and unit tests cover it. One reviewer finding was fixed in the branch. Approve with nits.

## Scope of Change
- Files changed: 8 (+~420 / -~20)
- Areas touched: web_app, web_docs
- Commits: 97f908059 feat(web_app): Analysis page snaps on phones, screens animate in and out, floating Continue; d810c6b03 fix(web_app): hold a returning screen's figure intro until the screen is live
- Range reviewed: `2495f6635..d810c6b03`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The e2e check's census payload is a labelled test fixture inside `e2e/analysis-phone-snap.check.mjs`, served only
to that check's browser through route interception; nothing in `web_app/src` holds a number.

## Strengths
- No new chart logic: it reuses `FloatingNext`, the existing masked-title rise and the CSS intros, and only adds when they play.
- The oversized-snap-area trap (a page-sized `body` stop making every position valid) was found in the browser and avoided.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in d810c6b03: `hooks.ts` `inViewStep`: `away` cleared at the first pixel in view, so a returning figure's intro ran
  while the spread was still at a quarter opacity and could finish unseen. `away` now holds until the screen is live
  (unit test step added; browser check re-run, all passed).
### 🔵 Nits / suggestions (Minor)
- Desktop gets the fade, replay and floating bar too. The reviewer read #920 as phones only, but its Done when says
  "on phones and desktop" and "a primary next is always visible", so this is intended. Worth one look on a desktop.
- `FloatingNext` is imported from `components/stance/`, not moved to `components/story/` as the issue's Contract suggests
  when two pages share it; `KineticText` isn't used (the page's `TitleBlock` rise is the same calm entrance).
- An off-screen section sits at 0.25 opacity; a `@media print` reset would help if the page is ever printed.
- `data-state` is set imperatively on `[pos, ready]`; keys are stable so no remount drops it today.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/920-…`, `Closes #920` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | fixture confined to the e2e check |
| UX: simple first | Yes | one calm motion, no new controls |
| Docs | Yes | `data-explorer-matrix-map.md` |
| Tests | Yes | `inView.test.ts` + browser check |

## Test Coverage
Ran `npx vitest run src/components/matrix src/components/stance` (533 passed before the fix; matrix 15/15 after),
`npx tsc --noEmit`, `npx vite build`, and `node e2e/analysis-phone-snap.check.mjs --fixture` at 390x844, 360x640 (touch) and
1440x900: 27/27, also after the fix. Not run on the real census files (not generated in this cloud session) or a real device.

## Verdict
approve-with-nits
