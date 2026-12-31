---
pr: 5874
issue: 5723
branch: fix/5723-worktree-vite-cache
title: "fix(web_app): a worktree's preview keeps its own Vite library cache"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code (self-review)
head_sha: 6022e09d9b0a12ed14719e14bc13b6ccf0d78e6d
verdict: approve-with-nits
---

# PR Review: a worktree's preview keeps its own Vite library cache

## Summary

A preview started in a worktree with a linked `node_modules` keeps its prepared libraries in its own folder.

## Checked

- One new test failed before the change; the tests use Vite's own config resolver on temporary folders.
- Whole web suite: 5,734 passed. Type check clean.
- A real preview from this worktree wrote only to `web_app/.vite-cache`.
- With a real `node_modules` (the main checkout, CI, Docker), the setting is unset and Vite's default stays.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Each worktree's first preview prepares its libraries again, so it starts a little slower.
