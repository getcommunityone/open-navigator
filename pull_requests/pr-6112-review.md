---
pr: 6112
issue: 5998
branch: fix/5998-reels-linked-clip-first
title: "fix(reels): a copied clip address opens that clip"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: claude-code (self-review)
head_sha: b0740ab6f39ff12a9042f54d84ac94d5bdd18b72
verdict: approve-with-nits
---

# PR Review: a copied clip address opens that clip

## Summary

A copied clip address opens its own clip, and the page says so when we no longer serve it.

## Checked

- The new route uses the list's own columns, safety rule, unsafe-words filter and name filter. The privacy test now lists it.
- New API tests failed before the fix. Whole Python suite: 15,874 passed, 120 skipped, 2 failed. Both also fail on `main`: #6109, and one that fails only when the suite is started in the background (it passes run directly).
- Whole web suite: 6,035 passed. Type check clean. Looked at in a browser with stand-in data at 390 and 1280 px.
- The route is added last, so `/api/reels/overview` still reaches the overview.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. Not tried with real clips.

### 🔵 Nit (Minor)

- The linked clip is asked for while the list is still loading, so an address whose clip is on the first page makes one extra request.
