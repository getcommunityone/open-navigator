---
pr: 5439
branch: feat/5438-bottom-nav
title: "feat(web_app): one bottom navigation bar on desktop and phone; header is logo and search"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: authoring agent (frontend specialist), self-review; no separate reviewer
head_sha: f81cd62e64397d05af4c24a79d20f957bdcaa128
verdict: approve-with-nits
---

# PR Review: one bottom navigation bar

**Held for owner review: do not merge until the owner says so.** Stacked on #5433.

## Summary
The bottom bar now serves desktop and phone; the header is logo, search and account. Frontend and one doc page.

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Navigation only; no data changes.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- The header no longer names the reader's town (#1191). Pages name their own place; owner to confirm.
### 🔵 Nits / suggestions (Minor)
- The manual `web_app/e2e/*.check.mjs` scripts still look for the old header menu.
- At 320px the search words box is narrow (74px).
