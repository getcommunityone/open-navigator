---
pr: 5057
branch: fix/4687-site-search-stalls
title: "fix(discover): stop site search on dead hosts and skip hosts leased to another reader"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: ef45c1c6516e2b8961292961a3dc8b380a11c47d
verdict: approve-with-nits
---

# PR Review: fix(discover): stop site search on dead hosts and skip hosts leased to another reader

Read by an independent reviewer, then each finding was checked against the code.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Fixed: a `host` value in a todo row kept its `www.`, so a hand-edited row could miss the local lookup. The host now comes from `website_url` on both sides.
- A reset connection also ends the site search, and the browser fallback after it is skipped. That is intended for a dead host; a site that resets once is read again on the next run.

## Verdict

Approve with nits.
