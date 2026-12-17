---
pr: 4236
branch: feat/4224-dollar-a-year
title: "feat(web_app): ask for $1 a year after an action, through Zeffy or PayPal"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code (author session)
head_sha: a5dcde4952168a38748f882ddf2579f238f84024
verdict: approve-with-nits
---

# PR Review: feat(web_app): ask for $1 a year after an action, through Zeffy or PayPal

## Summary

After a reader adds a meeting to a calendar, sends it on, or contacts an official, one small card asks for $1 a year, with
the reason. It links to our own Zeffy form and PayPal button. A town's Community tab ends with the same card. The session
that wrote the change also wrote this review; no second reviewer read it.

## Scans

- **Secrets:** none. The Zeffy and PayPal addresses are public donation pages.
- **Fabricated data:** none. The only amounts shown are $1 and $0, and a test checks that. No figure about costs or donors.
- **Personal data:** none stored. The browser tab remembers only that the ask was shown.
- **Privacy and destructive changes:** none.

## Checks

- 51 tests pass in `src/components/actions` and `src/pages/town`; type check passes. CI runs the production build.
- Story card checked in a browser at 390 and 1366 px. The Community tab was checked by tests only, not in a browser.

## Findings

### 🔴 Blocking (Critical)

None. Found and fixed before review: on story pages the main button's text took the page's link colour and couldn't be read.

### 🟡 Should fix (Important)

None here. Completed Zeffy and PayPal gifts aren't counted yet: #4234.

### 🔵 Nit (Minor)

- The card shows once per visit, so a reader who already saw it finds no ask at the end of the Community tab.
- Zeffy and PayPal clicks both send `donate_start` with `method: communityone`, so reports can't tell them apart.

## Verdict

**approve-with-nits**
