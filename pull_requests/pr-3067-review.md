---
pr: 3067
branch: fix/3060-info-popover-covered
title: "fix(web): the ⓘ explanation draws above the page and reads as bullets"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent review agent), every finding checked against the code and a headless browser
head_sha: 4b747fda62828b1a0a510d57deebb92d7b97fb5b
verdict: approve-with-nits
---

# PR Review: fix(web): the ⓘ explanation draws above the page and reads as bullets

## Summary
The ⓘ after a story headline (`HowCalculated`, #2597) now opens its explanation in a portal on `document.body` with
fixed coordinates taken from the ⓘ. It opens below the ⓘ, or above it when there's no room, stays inside the window and
follows the ⓘ on scroll and resize. The text is split into one bullet per sentence by the new `howCalculatedLines()`.
I ran my own headless check on the home page and the data centers story, at desktop and phone sizes. The panel's parent
is `BODY`, 16 of 16 sample points across it hit the panel, it stays inside the window, and Escape, a tap outside, the
ⓘ again and Enter all behave. Verdict **approve-with-nits**. One Done-when line isn't fully met: unit tests cover the
sentence split but not the portal or placement. That and the other findings below don't block the merge.

## Scope of Change
- Files changed: 4 (+127 / -12), not counting the bot's review file
- Areas touched: web_app, web_docs
- Commits:
  - 9031eb94d fix(web): the ⓘ explanation draws above the page and reads as bullets
  - 4b747fda6 docs(web_docs): the ⓘ explanation as bullets in a popover nothing covers
  - b3da57ce5 docs(pr-3067): auto-write rubric review [skip review] (bot; this file replaces it)
- Range reviewed: `4998551d0..4b747fda6` (code). The review commit sits on top of that.

## CI Status
Read on 2026-12-10, head `b3da57ce5`:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending |
| Documentation Build (Docusaurus) | pending |
| Backend Tests (Python) | pending |
| API Types (OpenAPI -> TypeScript) | pending |
| PR conventions (linked issue) | pass |
| CodeQL (actions, javascript-typescript) | pass; python pending |

The required checks were still pending when this was written. Before merging, confirm they're green on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. The only numbers are in the test fixtures (`HowCalculated.test.tsx`). The
  panel shows the caption's own `method`/`basis` text. When there's no text, the ⓘ isn't drawn (`if (!lines.length)
  return null`).
- **Personal data / privacy:** clean. No people, storage or logging.
- **Destructive or bulky data changes:** clean. This review adds two screenshots (about 300 KB) under
  `pull_requests/assets/pr-3067/`.

## Strengths
- It fixes the root cause rather than raising a z-index: the panel leaves the headline's stacking context through
  `createPortal(..., document.body)` and uses `position: fixed; z-index: 1000`.
- The panel is hidden for the one frame before it's measured (`visibility: hidden`), so it never flashes at 0,0.
- Tap-outside now also ignores taps inside the portal panel (`panel.current?.contains(t)`). Without that, moving the
  panel out of `root` would have closed it on every tap inside it.
- Scroll is caught in the capture phase (`addEventListener('scroll', place, true)`), so the panel also follows the ⓘ
  when an inner container scrolls on the story pages. The listeners are removed when the panel closes.
- The panel sets its own font, weight and style, so it no longer inherits the headline's display face. Confirmed in the
  browser: the computed `font-family` is Source Sans 3.
- The docs change is in the governed page (`web_docs/docs/development/story-captions.md`), as AGENTS.md "Docs with the
  change" requires.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **`web_app/src/components/stance/HowCalculated.test.tsx:17` and `HowCalculated.tsx:59-82`: no unit test for the
   portal or the placement.** The issue's Done-when says "Unit tests cover the sentence split **and the portal
   rendering**". The new tests cover `howCalculatedLines` and `HowCalculatedBody`. The only test that renders the
   component is the old closed-state one, which asserts that `how-calculated-panel` is *absent*. So nothing would fail
   if the portal were removed, or if the flip-above or clamp arithmetic in `place()` broke.
   - How verified: I read the test file. `web_app` has no `jsdom` or `@testing-library` (`ls node_modules/jsdom`
     fails), so the open state can't be rendered in vitest as it stands.
   - Fix: move the arithmetic in `place()` into a pure exported function, for example
     `howCalculatedPosition(anchor, size, viewport)`, and unit-test its three cases: room below, flipped above, clamped
     to the left/right edge. Add a `web_app/e2e/how-calculated.check.mjs` like the other `*.check.mjs` scripts that
     asserts the panel's parent is `BODY` and that `elementFromPoint` samples hit it. The PR body says a browser check
     was run, but it attached no screenshots. Mine are linked below.

### 🔵 Nits / suggestions (Minor)
1. **`HowCalculated.tsx:126`: reading order for screen readers.** The `role="note"` panel is now the last child of
   `body`, so a screen reader's virtual cursor reaches it only at the end of the page. Before, it came straight after
   the button. `aria-controls` is kept, but only some screen readers act on it. Verified: the computed
   `panel.parentElement.tagName` is `BODY`. Suggestion: add `aria-describedby={open ? panelId : undefined}` on the
   button, so the text is read with the focused ⓘ.
2. **`HowCalculated.tsx:11`: a sentence that really ends on a single capital or on "U.S." is joined to the next one.**
   `howCalculatedLines({ basis: 'Meetings rose across the U.S. The public spoke in 12.' })` returns one line. I
   reproduced this with the same regexes in Node. Two sentences in one bullet is a safe failure and today's captions
   don't hit it, so this is only a note.

### Pre-existing, logged as a follow-up
- **On a story page, Escape with the ⓘ open also closes the story** (`StoryClose.tsx`, `onKey` capture listener). In
  the headless check, `/stories/data-centers` went to `/` after Escape at both sizes. `StoryClose` keeps Escape only
  for modal dialogs, focused fields, map cards and `[data-keeps-escape]`, and the ⓘ panel is none of these. The same
  code is on `main`, so #3067 didn't cause it. Logged as #3071 (`bug`, `action-item`). It would be a small addition
  here if the author wants it, because the issue asks that Escape "close it".

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/3060-info-popover-covered`; body says `Closes #3060`; the issue has all four parts |
| Conventional Commits | ✅ | Both commits use `fix(web)` / `docs(web_docs)` with the co-author trailer |
| No fabricated data | ✅ | Caption text only; no ⓘ without text |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | ✅ | Title, place control and scope are unchanged; only the popover moved |
| Match evidence on filtered tiles | n/a | No `dangerouslySetInnerHTML`; text is rendered as React children |
| Docs | ✅ | `story-captions.md` updated (#3060 section) |
| Telemetry and logging | n/a | |
| Tests | ⚠️ | Split and bullets are tested; portal and placement aren't (🟡 1) |
| Shared libraries | n/a | |
| AGENTS.md #2630 numbers card | ✅ | Desktop screenshot: the card and all six KPI rows stay in the left column with the popover open; nothing moves |
| Jev public lines (#3043/#3044) | n/a here | The popover still shows "The public was against data centers in 160 of 183 meetings…". Issue #3060 doesn't ask for it to be removed; #3044 (open) does |

## Test Coverage
Run locally in the PR worktree at `4b747fda6`:
- `cd web_app && npx tsc --noEmit`: clean (exit 0).
- `npx vitest run src/components/stance src/components/home --reporter=json`: 673 passed, 0 failed.
- Headless Playwright check against a dev server on port 5193 proxied to the local API, at 1280×800 and 390×844:

| Page | Panel parent | Panel rect (l,t,r,b) | Sample hits | Bullets | Inside a tap | Escape | Outside tap | ⓘ twice | Enter |
|---|---|---|---|---|---|---|---|---|---|
| `/` desktop | BODY | 308,238,648,445 | 16/16 | 5 | stays open | closes | closes | closes | opens |
| `/` phone | BODY | 42,185,382,393 (vw 390) | 16/16 | 5 | stays open | closes | closes | closes | opens |
| `/stories/data-centers` desktop | BODY | 484,151,824,359 | 16/16 | 5 | stays open | closes (and leaves the story, #3071) | closes | closes | opens |
| `/stories/data-centers` phone | BODY | 42,112,382,320 (vw 390) | 16/16 | 5 | stays open | closes (and leaves the story, #3071) | closes | closes | opens |

After a wheel scroll, the panel was still 6 px below the ⓘ, so it follows the ⓘ.

Screenshots (review check): [desktop 1280×800](assets/pr-3067/review-home-desktop-1280.png),
[phone 390×844](assets/pr-3067/review-home-phone-390.png).

## Verdict
**approve-with-nits.** The popover is drawn above the page and is fully readable at both sizes, the bullets split
correctly, and the close behaviours are kept. Before merging, wait for the required CI checks to go green. Adding the
placement unit test or e2e check (🟡 1) would meet the issue's last Done-when line in full. Escape on story pages is
tracked separately in #3071.
