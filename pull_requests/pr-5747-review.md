---
pr: 5747
issue: 5738
branch: fix/5738-right-website-per-place
title: "fix(dbt): a place's website is the one its sources agree on (#5738)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 943dd9754e41a7790e144527a1032d4297a23f97
verdict: approve-with-nits
---

# PR Review: a place's website is the one its sources agree on (#5738)

## Summary

One model now picks the website for each place, and every reader takes its answer. An independent reviewer tried to break the
first version and found four blocking problems. All four are fixed here.

## Scope of Change

- **New:** `int_jurisdiction_best_website`, with a unit test, and the docs page.
- **Changed:** `jurisdictions`, `jurisdiction_mapping_analysis`, the override seed, the address checker and the channel check.
- About 2,210 of 38,421 places get another site. 13 lose theirs, because a stranger holds the only address we have.

## Findings

### 🔴 Blocking, all fixed

1. Old addresses that forward to gambling, spam and pornography could be served. They are now dropped, even when nothing else is on record.
2. A neighbour's .gov could beat the place's own (Lake City, Peachtree City). It now counts only as an ordinary agreed site.
3. The unit test failed for Norwalk: the old address was served instead of the .gov it forwards to.
4. The published contract was out of date. `models.odcs --check` passes.

### 🟡 Worth fixing, all fixed

- Shared hosts (Google Sites, Facebook, state portals) are told apart by page, and a sign-in page is not a new address.
- Several states were still served an office's site. They are in the seed.
- Two other places ranked websites with their own rules. Both now read this model.

### 🔵 Nits, left

- When robots.txt blocks the `www.` host, the checker still records that the bare address has no host.
- Groton city and town share a name, so either can get the other's site.
- A lapsed address that still opens under its own name, with a stranger's content, isn't caught: the rule sees only forwards.

## Rules checked

Content safety (tested), .gov addresses read politely as `open-navigator`, transformation in dbt only, primary key tested, docs in
the same PR, no private data.
