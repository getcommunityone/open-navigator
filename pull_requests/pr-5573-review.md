---
pr: 5573
branch: feat/5572-donate-every-state
title: "feat(web_app): Donate shows in every state, through PayPal outside the seven where we may ask"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 43e64788d71342d94f42ed2580a309b0d4cd5013
verdict: approve-with-nits
---

# PR Review: feat(web_app): Donate shows in every state, through PayPal outside the seven where we may ask

## Summary

The plain Donate link in the header, the account menu and the footer shows to every reader. In a state on `ASK_STATES` it opens
our own Zeffy form, as before. Elsewhere, and with no town known, it opens our PayPal Giving Fund page. The
About page said "we ask only in some states for now"; it has the same PayPal link instead.

![The header with Donate at 1440, 1024, 768 and 390 px](assets/5573/header.png)

## Scope of Change

`useGiveHref` and its test, the header, the footer, the About page's Get involved cards and their tests, a comment in `givingStates.ts`, and three docs pages. No API,
data or route change. `ASK_STATES` and the $1 a year card don't change.

## CI Status

All required checks were green on `43e64788d`. The checks run again on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- **A legal question stays open, by the owner's decision.** Many states want a charity to register before it asks their residents
  for money. Whether a link to PayPal Giving Fund counts as our own request is question 6 for a lawyer in
  `nonprofit-law-and-neutrality.md`. The owner was told this on 29 December 2026 and chose to show the link now. The page
  records the decision and the one hook to change if the answer is that it counts. This review doesn't say the link is legal.

### 🔵 Nit (Minor)

- PayPal's page suggests $25 and up. "Other" takes $1 (#4625).
- We can't count a gift made through PayPal Giving Fund: it is paid to them, not to our account (`donations.md`).

## Neutrality, privacy and giving

- The link goes only to CommunityOne's own page. No other organization, candidate, party or place of worship gets a give link.
- The reader's saved town picks the form in the browser. Nothing new is collected or sent.

## Verification

- `useGiveHref`, `SiteHeader`, `SiteFooter`, `givingStates`, `DollarAsk`, `GetInvolved` and the seven guard tests: 74 passed.
- A local copy at 360, 375, 390, 768, 1024 and 1440 px on Home, and 390, 1024 and 1440 px on Search: no sideways scroll, no page
  errors. Donate is 44 px high. It gives way under 375 px, and beside a search box under 1024 px, where the menu and the footer
  have it.
- Both links' addresses were read from the page. Neither form was opened, and no gift was made.

## Verdict

**approve-with-nits**
