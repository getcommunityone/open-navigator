---
pr: 5521
issue: 5518
branch: fix/5518-first-read-keeps-token
title: "fix(web_app): a server problem on page load no longer signs the person out"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude-code (self-review)
verdict: approve-with-nits
---

# PR Review: a server problem on page load no longer signs the person out

## Summary
Closes #5518. One rule for every read of the account: only a 401 or 403 removes the sign-in token.

## Findings
### 🔴 Blocking
None. A token the server rejects is still removed, both here and in `lib/api.ts`, and signing out by hand is unchanged.
### 🟡 Should fix
None.
### 🔵 Nits
- After a failed first read, the token is kept while the page looks signed out. The one place that uses the token directly, `LocationContext`, also checks `isAuthenticated`, so nothing acts on a half-signed-in state.
- The test that `AuthContext` uses the rule reads its source text, as it did before.

## Tests
`authRefresh.test.ts`, `accountTown.test.ts` and `api.test.ts`: 53 passed. The type check is clean.

## Verdict
approve-with-nits
