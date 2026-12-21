---
pr: 5057
branch: fix/4687-site-search-stalls
title: "fix(discover): match leased hosts by website address, and document lease skipping"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: ef45c1c6516e2b8961292961a3dc8b380a11c47d
verdict: approve-with-nits
---

# PR Review: fix(discover): match leased hosts by website address, and document lease skipping

Read by an independent reviewer, then each finding was checked against the code.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Fixed: a `host` value in a todo row kept its `www.`, so a hand-edited row could miss the local lookup. The host now comes from `website_url` on both sides.
- #5023 merged first with the rest of this change; after the merge this PR holds only the host fix, its test and the docs.

## Verdict

Approve with nits.
