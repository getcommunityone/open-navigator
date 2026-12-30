---
pr: 5629
branch: fix/5625-about-donate-card
title: "fix(web_app): the About page's Donate card opens our form or PayPal, not an email (#5625)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: c022840f1
verdict: approve
---

# PR Review: the About page's Donate card opens our form or PayPal (#5625)

## Summary

The card said to email us to give. It now opens our own form or PayPal in the seven states on `ASK_STATES`, and PayPal alone everywhere else.

## Scope of Change

`GetInvolved.tsx`, its test, and one paragraph of `donations.md`.

## CI Status

See the PR checks for this commit.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

None.

## Neutrality and privacy

Outside `ASK_STATES`, and with no town known, the card says who takes the gift and doesn't ask for one, as the owner decided in #5572. The gifts are for CommunityOne only. Nothing about the reader is sent: the saved town only chooses which card is drawn.

## Verification

The `GetInvolved` and `About` tests pass, and they check both cards and that no card says to email us to give. Type check clean.
