---
pr: 4291
branch: fix/4288-dollar-ask-manners
title: "fix(web_app): keep the $1 ask off the help page and remember a reader's no"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: the $1 ask keeps its manners

## Summary

The ask moves from the Community tab to the end of the taxes tab, remembers "Not now" for 90 days and a press to give for
a year, and says the gift repeats.

## What was checked

- **Who put it on Community.** An earlier change of ours (#4236), not the owner. The owner's brief (section 14) says not to
  interrupt urgent assistance, so moving it follows the owner.
- **Browser at 390 px, live local API:** no ask on Community; the ask on taxes; "Not now" closes it and it stays away
  after a new visit; a press to give is kept for 365 days. The payment pages were blocked, so none was opened.
- **Storage holds only a time.** `give_ask_quiet_until` says nothing about the reader or what they pressed.
- **Blocked storage** breaks nothing: the ask may show again. Covered by a test.
- **No figure** other than the $1 ask and the $0 tip; the existing test still holds.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A press to give isn't proof of a gift, so a reader who changed their mind isn't asked again for a year. #4234 (payment
  webhooks) would tell us more.
- PayPal's own page decides whether its gift repeats; "Give $1 a year" describes the Zeffy form.

## Verdict

**approve-with-nits**
