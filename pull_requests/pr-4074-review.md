---
pr: 4074
branch: feat/4060-city-reply-queue
title: "feat(mcp): review queue for the replies cities send readers, and publish confirmed counts"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: general-purpose subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: review queue for city replies

## Summary
Four MCP tools list readers' replies, check a count against the city's own page, and record it or hold it for the owner.
A confirmed count goes to bronze and reaches the map at the next dbt build.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. A count is recorded only when the city's own page shows it, or the owner decides.
- **Personal data:** the queue shows the stored text, with email addresses and phone numbers already removed.
- **Destructive or bulky changes:** none. A rejected reply is marked, not deleted.

## Findings
### 🔴 Blocking (both fixed in the branch)
1. One call could claim the owner had approved a number and skip the page check. Recording and the owner's decision are now
   separate tools, and the second works only on a reply already held for the owner.
2. A page on a shared host, such as Facebook, counted as the city's own site. It no longer does.

### 🟡 Should fix (all fixed in the branch)
3. A page that shows the cap would "confirm" a count equal to the cap: that now goes to the owner.
4. Page reads are cut off at a size limit while streaming, not after.
5. A count that differs from one already held, or an unknown cap, goes to the owner.
6. A run that stopped halfway can be finished without recording the count twice.

### 🔵 Nits (left)
- The owner's decision is a separate call, but the server can't prove a person made it. The tool text says to ask first.
- The final `record` SQL has run only against fakes. The queue's earlier SQL ran on the local warehouse, rolled back.

## Checked on real data (2026-12-16)
- dbt build of the six models and seeds: 47 steps passed, 0 failed, including the new staging model.

## Verdict
Approve with nits.
