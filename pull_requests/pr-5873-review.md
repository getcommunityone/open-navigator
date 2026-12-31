---
pr: 5873
issue: 5668
branch: fix/5668-jobs-checkout-cut-off-update
title: "fix(core-lib): a jobs checkout cut off by a restart is put right"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code (self-review)
head_sha: 28bc83f929fe3848398f36ed89ce67f6c4b926c4
verdict: approve-with-nits
---

# PR Review: a jobs checkout cut off by a restart is put right

## Summary

The next job repairs a jobs checkout whose update a restart cut off, and the owner hears once a day about one that has other changes.

## Checked

- New tests with real git: a cut-off update, a bare lock, a lock newer than the start, a held lock, hand edits.
- Whole suite: 14,934 passed, 118 skipped.
- Rehearsed on a throwaway copy of this repository: 51 changed files, half written, and it ended clean on `origin/main`.
- Nothing is deleted: the lock is renamed and the leftovers are stashed. The repair runs only while the checkout's own lock
  is held alone, so no job is running from it.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in the code. It has not run on the owner's machine.

### 🔵 Nit (Minor)

- The stash list is shared with the main checkout, so the kept leftovers show up there, labelled. The issue asks for a stash.
- A changed file with no `index.lock` counts as an edit, even if a restart caused it.
