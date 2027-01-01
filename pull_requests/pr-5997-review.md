---
pr: 5997
issue: 5888
branch: fix/5888-local-officials-on-phones
title: "fix(home): the officials total says local officials on phones too"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code (self-review)
head_sha: 4bc62207d56f67a7c6797b78bb501bf04f888e75
verdict: approve-with-nits
---

# PR Review: the officials total says local officials on phones too

## Summary

The officials total reads "local officials" on phones, so it no longer looks like the larger count on the button below it.

## Checked

- The new test failed before the change. Whole web suite: 5,960 passed. Type check clean.
- Drawn on its own at 320, 360 and 390 px, every label stays on one line and nothing overflows.
- Both pages that show the totals use this component, so they agree.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The two counts still differ. The issue accepts distinct labels; one shared source would be a larger change.
