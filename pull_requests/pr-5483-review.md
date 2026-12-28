---
pr: 5483
branch: fix/5482-spending-box-squeezed
title: "fix(home): give the Government spending box's text room in the right column (#5482)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: the author's own read against the rubric (Claude Fable 5.2), after the automated scan; no second reader for a two-line layout fix
verdict: approve
---

# PR Review: fix(home): give the Government spending box's text room in the right column (#5482)

## Summary
A layout fix in one component. In Home's 290 pixel right column the Government spending box (`MoneyMovesTeaser`) squeezed
its text to 44 pixels, one word to a line. The text block's flex basis goes from 0 to 180 pixels, so the button wraps
under the text in a narrow column. The button is also 44 pixels tall now (it was 37).

## Scope of Change
- `web_app/src/components/MoneyMovesTeaser.tsx`: two style values and a test id.
- New: `web_app/src/components/MoneyMovesTeaser.test.tsx`.
- Pictures: `pull_requests/assets/5483/`.

## CI Status
See the PR checks on the head commit. Frontend Build and API Types must be green; Backend Tests and Documentation Build
skip (no Python or docs change).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The box still shows the figure the server gave; the test's figures are stand-ins named
  `TEST-AMOUNT`, and they stay in the test.
- Personal data: none.
- Destructive changes: none.

## Strengths
- The fix is the cause, not a patch over it: a basis of 0 never asked for room, so `flex-wrap` could never wrap.
- Measured before and after in a browser at both widths Home shows the box in (the table in the PR description).

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### Nits
- The wide-row case (700 pixels or more, one line) is argued from the measured sizes, not seen in a browser: Home never
  shows the box that wide.
- The test checks the style values, not the laid-out result: the web app's tests have no layout engine. The browser
  check covers the result.
- The box's styles are inline, unlike the Tailwind classes of the newer Home parts. Left as it was.

## Repo-Rule Compliance
- Issue first: #5482 with the four parts and `Story: CORE-4.2`, opened from what the check of #5481 found; branch
  `fix/5482-spending-box-squeezed`; PR says `Closes #5482`.
- UX, simple first: nothing added. The home numbers card and its rows are untouched.
- No fabricated data: see Scans.
- Docs with the change: none needed; no behavior, contract or data changes.

## Test Coverage
- `MoneyMovesTeaser.test.tsx`: 3 tests passed (the text's flex basis, the button's height, the server's figure shown).
- Type check on the two files: clean. eslint: clean.
- Browser at 1440 by 900 and 390 by 844, signed out: text width, box height and button height before and after; no
  sideways scroll.
