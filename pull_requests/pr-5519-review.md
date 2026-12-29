---
pr: 5519
branch: fix/5516-mission-strip-under-header
title: "fix(web_app): the nonprofit line sits in a pale strip under the header on Home (#5516)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: claude-opus-5-6 (author's session)
verdict: approve-with-nits
---

# PR Review: the nonprofit line sits in a pale strip under the header on Home (#5516)

## Summary

The dark strip above the logo is gone. On Home the same words and the Our mission link sit in a pale strip under the
header and scroll away with the page, as in all three prototypes. The footer keeps the line and link on every page.

## Scope of change

- `web_app/src/components/MissionStrip.tsx` (new) and its tests; drawn by `web_app/src/pages/HomeV9.tsx`.
- `web_app/src/components/SiteHeader.tsx`: the strip and its styles removed, room above the top row, the account menu's
  height rule.
- Two header test files and the Maps "Back to the top" test, which named the old link.
- `web_docs/docs/guides/site-navigation.md`, `development/top-navigation-decision.md`, `development/brand-kit.md`.

## Rules checked

- **The owner's words are unchanged**, and a test ties the strip to the footer's text.
- **Neutral wording, no made-up data, no text forced into capitals.** Nothing new shows a number.
- **Targets.** Our mission is 44 px tall (24 px before). Focus ring 2 px, #0f766e, outside the link.
- **Docs with the change.** The three pages that said "at the top of every page" are corrected in this PR.

## Checks run

- `npx vitest run` on the changed files, the header and footer tests, Home's tests and the seven guard tests: **128
  passed, 0 failed**. Scoped `tsc`: exit 0. `eslint`: 0 errors, one warning that was there before.
- Local browser, signed out:

| Screen | Header | Strip | Headline starts | Sideways scroll |
|---|---|---|---|---|
| Home 1440×900 | 0 to 97 | 97 to 142 | 176 | none |
| Home 390×844 | 0 to 97 | 97 to 153 | 173 | none |
| Home 320×568 | 0 to 97 | 97 to 172 | 192 | none |

- Scrolled 400 px, the header stays at 0 and the strip is off the screen.
- Our mission opens `/about#impact`, with that section 160 px from the top of the screen.
- The account menu fits above the bottom of the screen or the phone's bar in all ten cases tried: signed out at 1440×900,
  1440×600, 768×1024, 390×844, 390×667 and 320×568; signed in (a stand-in account) at 1440×900, 390×844, 390×667 and
  320×568.
- Reels and About show no strip, and their header is 100 to 102 px tall.
- GitHub's accessibility check failed on the first push: the strip sat outside any labelled part of the page (axe
  `region`, moderate). It is now a section labelled "Who runs this site". Run again on the local site with real data,
  the check no longer reports the strip.

Pictures: `pull_requests/assets/5519/`.

## Not checked

A real phone, Safari, Firefox, a screen reader.

## Blocking

None.

## Found, not caused here

- With real data, the same check reports six meeting cards on Home (`label-content-name-mismatch`, serious): a card's
  spoken name leaves out words shown on it. GitHub's check uses stand-in data and doesn't see it. It goes in the issue
  for the Home rebuild, which redraws those cards.

## Nits

- On a phone at 320 px the strip is 75 px tall, because the words take three lines.
- Claude's prototype also shows the strip on My Town and Maps. The other two show it on Home only, which is what this does.
- On a phone the header still has a second row for the town button, which none of the prototypes have. That belongs to
  the Home rebuild.
