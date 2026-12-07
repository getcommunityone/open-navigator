---
pr: 2156
branch: fix/1763-home-card-dom-order
title: "fix(home): home card document order matches the phone's drawn order"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(home): home card document order matches the phone's drawn order

## Summary
On phones the home story card drew the map under the headline using CSS `order`, while the DOM (and so Tab and screen-reader order) put the map after Start. The PR adds a small `HomeStoryCardBody` that renders head → map → rest in the DOM under 768px and the old text column → map at 768px and wider. It removes the CSS `order` rules and extends the phone e2e check to assert DOM and Tab order. Correct and well scoped. Nits only.

## Scope of Change
- Files changed: 7 (+112 / -12)
- Areas touched: web_app / web_docs
- Commits: f6c1848 fix(home): home card document order matches the phone's drawn order (#1763)
- Range reviewed: `61324da..f6c1848`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (layout only). Personal data: clean. Destructive data changes: none.

## Strengths
- It fixes the order at the source (DOM), the approach WCAG technique C27 recommends, rather than tabindex hacks.
- The map keeps index 1 among the body's children in both layouts, so a topic change still recolours it in place (#1416). Only the text wrappers are keyed. Verified by reading `HomeStoryCardBody.tsx` and `HomeTopicStoryCard.tsx`.
- `useMediaQuery` reads `matchMedia` on first render (#1757), so the map isn't built twice on load.
- The e2e check now asserts the real Tab order.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The three card files weren't re-indented after wrapping their JSX in `head={<>…</>}` / `rest={…}` / `map={…}`, so the nesting is hard to read. Cosmetic; a formatter pass would fix it.
- Crossing 768px on resize remounts the map (the tree differs per layout). This is acceptable and noted in the PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1763-…`, `Closes #1763` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Scope label matches filter | Yes | No change to scope handling |
| Docs | Yes | `web_docs/docs/guides/data-stories.md` |
| Tests | Partly | The e2e check (not in CI) asserts DOM and Tab order; no vitest component test for `HomeStoryCardBody` |
| Others | n/a | |

## Test Coverage
- `tsc --noEmit` clean; `vitest run` 1696 passed; `npm run build` OK.
- Playwright against a local dev server at 390×844 and 1280 wide confirmed the child order and positions.
- The e2e check against the live API wasn't run (syntax-checked only).

## Verdict
approve-with-nits. Merge once the required CI is green.
