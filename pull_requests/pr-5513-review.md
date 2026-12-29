---
pr: 5513
branch: fix/5512-account-menu-links-whole
title: "fix(web_app): the account menu's page links stay whole, and the menu fits a short phone (#5512)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: the author's own read against the rubric (Claude Fable 5.2); the automated scan ran first. No second reader: the change is three style rules and one wrapper, in one file.
verdict: approve-with-nits
---

# PR Review: fix(web_app): the account menu's page links stay whole, and the menu fits a short phone (#5512)

## Summary
The account menu (the Register/Login or profile button) leads with six page links: Home, Reels, Your Town, Maps, How
it works and Search. They are the only way to move between pages while a story hides the phone's bottom bar (#4138).

Two defects, both on main today:

- **Names broke in the middle.** #5451 dropped the style rule for these links, so they fell back to inline text, and
  "Your Town" and "How it works" sat on two lines, on every screen size.
- **On a short phone the last items could not be reached.** At 390 x 667 the menu ran from 96 to 707 px and the
  bottom bar starts at 610 px. The header does not move when the page scrolls, so scrolling the page never brought
  the Facebook, Github and HuggingFace sign-in choices into view.

This PR puts the six links in a two-column grid as wide as their names, where a name never breaks, and makes both
menus (signed in and signed out) stop above the bottom of the screen and the phone's bar and scroll inside
themselves.

The links, their order and where they go are unchanged. No address, API or data changes.

## Scope of Change
- `web_app/src/components/SiteHeader.tsx`: three style rules (`.sh-dd-navs`, `.sh-dd-nav`, `.sh-dd-menu`), a
  wrapper around the six links, `width: undefined` on each link, and the `sh-dd-menu` class on both menus.
- `web_app/src/components/SiteHeader.profileMenu.test.ts`: two new groups of tests, six tests.
- `web_docs/docs/guides/site-navigation.md`: two bullets under "Phone layout (no menu)".

## CI Status
See the PR checks on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. No number is shown or changed.
- Personal data: none.
- Neutrality: no wording changes.
- Content safety: no new feed, text or media from a third party.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix
Two, both found by measuring the page, and both fixed before the first push.

1. **The first shape left a ragged second column.** Making each link `inline-block` kept the names whole, but the
   second link of each row started wherever the first one ended. **Fixed:** a grid with two `auto` columns, so
   Reels, Maps and Search line up (columns at 9 and 111 px from the menu's edge).
2. **Whole names made a taller menu, and that showed a defect already on main.** Three whole rows take 51 px more
   than three broken lines (662 px against 611 px), and on a 667 px phone main's menu already ran under the bottom
   bar. **Fixed:** `.sh-dd-menu` caps the menu's height and lets it scroll inside itself. A dated note on issue
   #5512 records both changes to the contract, with a new "Done when" line for a 390 x 667 phone.

### Checked, and fine
- **The tests fail without the fix.** On the first shape: 7 passed, 2 failed. On the second shape, before the
  code followed: 8 passed, 4 failed. With the fix, `npx vitest run` on `SiteHeader.profileMenu.test.ts`,
  `SiteHeader.test.tsx` and the seven guard tests: 57 passed, 0 failed. Scoped `tsc`: exit 0. `eslint` on the
  changed files: no errors.
- **Every name on one line.** Local copy, signed out, menu opened with a real click, at 320 x 568, 390 x 667,
  390 x 844, 1440 x 600, 1440 x 700 and 1440 x 900: each of the six links is 41 px tall, the height of a
  one-line item. No sideways scroll at any of them. Also on the Reels and map pages at 390 x 667.
- **The last item can be reached.** 390 x 844: menu 96 to 758 px, bar at 787 px, nothing to scroll. 390 x 667:
  menu 96 to 602 px, bar at 610 px; scrolled to its end, the last item ("HuggingFace") ends at 593 px.
  320 x 568: menu 96 to 503 px, bar at 511 px, last item ends at 494 px. 1440 x 700: menu 74 to 670 px, last
  item ends at 661 px. 1440 x 900: all of it shows.
- **The keyboard reaches it too.** At 390 x 667, moving focus to the last item scrolls the menu itself (156 px)
  and the item sits at 552 to 593 px, inside the menu.
- **The scroll box does not cut the focus ring.** The ring reaches 4 px outside a link (2 px wide, 2 px away).
  The first-column and first-row links have 4 px to spare inside the box on the left and on top; the
  second-column links have 24 px on the right.
- **Only these menus change.** `.sh-dd-menu` is on the two account menus and nothing else; `menuBtn` itself is
  untouched (a test checks it stays `display: block; width: 100%`), so every other item in the menu is as before.
- **Other open work on this file.** #5379 also edits `SiteHeader.tsx`. This PR's lines are the style block and
  the menu markup; whichever merges second will need to bring in main.

### 🟡 Nits
- `104px` in the height rule is the phone menu's top (96 px) plus 8 px of air, typed as a number. If the header
  grows, the menu's foot moves down by the same amount. On a computer the top is 74 px, so the menu stops 30 px
  above the bottom of the screen.
- `100dvh` is not read by Safari older than 15.4 (March 2022). Those browsers skip the rule and show the menu as
  main does today: no worse than now.
- The tests read the source text, as the rest of this file's tests do (the test runner has no browser). The
  measurements listed here are from a real browser, by hand.
- The account menu shows "Maps" twice, in this top row and under Explore (recorded on #5511; the Explore section
  is the owner's decision from #672).

## Not checked
A signed-in menu in the browser (it carries the same class, and a test checks both menus do). A real phone, Safari,
Firefox, a screen reader. GitHub runs the whole suites.

## Pictures
- 390 x 844: `pull_requests/assets/5513/menu-before-390.png`, `menu-after-390.png`
- 390 x 667: `pull_requests/assets/5513/menu-before-390x667.png`, `menu-after-390x667-scrolled.png` (the menu
  scrolled to its end)

## Verdict
**approve-with-nits.** Nothing blocking.
