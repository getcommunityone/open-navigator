---
pr: 5504
branch: feat/5500-header-saved-feed-filters
title: "feat(home): a Saved link in the header, and the feed's filters on one line on a phone (#5500)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: feat(home): a Saved link in the header, and the feed's filters on one line on a phone (#5500)

## Summary
The three Home prototypes were updated again on 28 December 2026. Two put the reader's saved list one tap from the top
of the page, and all three keep the feed's filters to one line on a phone. This PR adds a **Saved** link to the header
and makes the four filter buttons one line that scrolls sideways inside itself below 640 px. On a 390 px phone the
first card of the feed starts 103 px sooner (1,252 px down, from 1,355).

The independent reviewer found nothing blocking and three things to fix in the first commit. All three are fixed in
the second commit, which this review covers. The merge is a squash, so only the fixed code reaches `main`.

## Scope of Change
- `web_app/src/components/SiteHeader.tsx`: the Saved link (`.sh-saved`, `data-testid="header-saved-link"`) and its
  rules by width.
- `web_app/src/components/feed/Feed.tsx`: `FILTER_ROW`, `filterScrollLeft`, `showChosenFilter`, `FilterRowBox`.
- Tests for both, and `web_docs/docs/development/top-navigation-decision.md`,
  `web_docs/docs/guides/site-navigation.md`.

## CI Status
See the PR checks on the latest commit. Backend Tests skips: no Python changed.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. No number is added to a page.
- Personal data: none. The saved list stays in the reader's own browser; the link sends nothing.
- Neutrality: no wording about legislation, candidates or religion.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix (found by the independent reviewer in the first commit, all fixed in the second)
- **The Saved link squeezed the header's search box.** Beside the search box (every page but Home) the link took
  about 96 px. Measured in a local browser at 640 px on `/maps`: 73 px left to type in, where `main` has 169. Fixed:
  beside a search box the link shows only from 1024 px. Measured after the fix: 168 px at 640, 260 at 768, 392 at
  1024 with the link, 486 at 1280. Home's header has no search box, so Home has the link at every width.
- **The issue said "at every width".** The code never did that on pages with a search box. The issue now has a dated
  note with the real rule; its original text is unchanged.
- **A test passed with the feature broken.** The row's scroll lived inside an effect that the tests only read as
  text. Fixed: it is one function, `showChosenFilter(row)`, tested with a stand-in row: it scrolls to a chosen filter
  that is cut off, leaves the row alone when the filter is in view, and does nothing in a row that shows every
  filter. The wiring (the `<nav>` holds the ref, and the effect runs when the filter changes) is still checked as
  text, and was seen working in a local browser.

### Checked, and fine
- **Phone, 390 px (local browser, beside a copy of `main`).** Filters one line, 52 px tall (148 before). First card at
  1,252 px (1,355 on `main`). Header 133 px (132 on `main`). Saved and the account button are both 44 × 44. The page
  never scrolls sideways.
- **The chosen filter is in view.** `/?feed=flags` at 375 px: the row is scrolled 367 px and the button sits at
  47–359 inside a row of 12–363. At 320 px the button (312 px) is wider than the row (296 px): it starts at the row's
  start and its last 16 px are past the edge. The page stays at the top in both.
- **Signed in on a narrow phone.** With a bell put in by hand: at 360 px the site's name gives way and the bell, Saved
  and account buttons fit (200–348); at 400 px the name shows and they still fit (the bell starts at 240, the name
  ends at 185).
- **The journey.** A real click on Save on Home's first card: "Saved". A real click on the header's Saved link: the
  saved list, with that decision, linked to `/decisions/:id`. (Save on a Home card was broken on `main`; #5503 fixed
  it and this branch carries that fix.) Picture: `pull_requests/assets/5504/journey-saved-list-phone.png`.
- **Wide screens.** At 1440 px "Saved" with its word sits beside Register/Login; the header is 117 px and the feed
  starts where it did.
- **Keyboard and screen readers.** The link is named "Saved decisions" at every width, which holds the word shown. It
  is marked as the current page on the saved list. The row's 4 px of padding keeps a button's focus ring inside the
  scrolling box.
- **Docs.** The diff removes no line of another change's text (`git diff origin/main -- web_docs` has no removed
  line). Every claim was checked against the code after the fix.
- **Tests.** The two changed test files, the Save button's and the seven guard tests: 10 files, 80 passed, 0 failed.
  Type check of the changed files: exit 0. ESLint: exit 0.

### Not checked
- A real phone, Safari, Firefox.
- A real signed-in session on a phone: the bell was put in by hand, and the real profile button may be wider than
  the 44 px stand-in. The 400 px rule leaves 47 px to spare.
- The whole test suite and build: GitHub runs them.

## Nits
- The class-name and CSS tests check strings, not layout. The layout itself was measured in a browser; an e2e check
  at phone width would hold it better.
- Home between 640 and 1023 px shows the word "Saved"; other pages show no link there. A reader moving between them
  on a tablet sees the link come and go. The account menu has the item on both.
- On a 320 px phone the last filter's final 16 px stay past the row's edge. Shorter words for that filter would fix
  it; that is a wording change for another day.

## Follow-ups
- #5502 (closed by #5503): Save on a Home card saved nothing.
- #5501: the guide's "Phone layout (no menu)" section describes an older header.

## Verdict
approve-with-nits
