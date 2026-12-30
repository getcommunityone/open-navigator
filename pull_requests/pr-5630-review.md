---
pr: 5630
branch: fix/5628-owner-screen-fixes
title: "fix(web_app): four tabs in the header, one follow card, and My Town opens the town you follow (#5628)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 6622cada2b6332cf47a1ec595a788761f74d2dd8
verdict: approve-with-nits
---

# PR Review: four tabs in the header, one follow card, and My Town opens the town you follow (#5628)

## Summary

Puts the header back to the prototypes' (Home, Reels, My Town, Maps, search, account), joins the two follow cards, gives the
town page its news and a "Laws and bills" block, and makes one rule decide which town is the reader's own.

## Scope of Change

- **Header and footer:** four tabs in one row from 1080 px; Change town, Saved decisions and Mission move to the account
  menu; Donate moves to the bottom of About; the footer keeps every link in quieter rows.
- **One town at a time:** `readerPlace` picks the town selected in this browser, else the account's, else the only town
  followed. My Town, Home, Reels, the header and the town page's own check all read it.
- **Town page:** News tab only when we hold a story, news first, and `LawsAndBills` from the existing legislation API.
- **Docs:** `top-navigation-decision.md`, `nonprofit-law-and-neutrality.md`.

No API, dbt or data change.

## CI Status

Every required check passed on `6622cada2`.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- `HomeV9` holds back the picture card while a signed-in reader's follows load. If that request is slow, they wait on a
  skeleton. It is the lesser evil next to a card that is drawn and then taken away.
- A bill with no page of its own is plain words with no source link yet.

## Neutrality and privacy

- Laws and bills show the title, number, status and date only: no side, no score, and no wording for or against.
- Donate opens the form where we may ask and PayPal everywhere else, by the existing `useGiveHref` rule.
- The place comes from the reader's own follows and browser; nothing new is stored, logged or put in the address.

## Verification

- `npx tsc --noEmit`: clean.
- The web tests for the changed files: 556 passed and 9 failed on the first run. The 9 held the old layout's expectations and
  were updated; the follow-up run left one header padding value, fixed and covered by CI's full run, which is green.
- Opened locally at 1440, 1100, 820 and 390 px: no page error and no failed API call. My Town was checked as a signed-in reader
  whose saved place is a whole state and who follows one town: it opens that town.
