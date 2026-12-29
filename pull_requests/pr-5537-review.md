---
pr: 5537
branch: fix/5536-no-account-in-console
title: "fix(auth): the reader's email and name are no longer written to the browser console"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 25b07c27e047c6d7d6f045d896d268ae5c316a60
verdict: approve
---

# PR Review: the reader's account details are no longer written to the browser console

## Summary

Signing in wrote the reader's email, name and account number to the browser's console, where any extension or anyone
looking over a shared computer could read them. The line is gone. It breaks the "never log emails" rule in `AGENTS.md`,
and nothing read it.

## What was checked

- The removed lines only wrote to the console. No state, redirect or request depended on them.
- The other console lines in `AuthContext.tsx` carry fixed words and an error object, never the account.
- The new test reads the file with its string literals removed and fails when the old line is put back (tried).
- 46 tests under `web_app/src/contexts` pass. GitHub's frontend build, API types and CodeQL are green.
- No behaviour a reader sees changes, so no page under `web_docs/docs/` needs an update.

## Findings

### Blocking

None.

### Should fix

None.

### Nits

- The test covers this one file. A lint rule for the whole app would catch the same mistake elsewhere.

## Verdict

**approve**
