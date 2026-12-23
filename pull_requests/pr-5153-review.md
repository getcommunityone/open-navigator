---
pr: 5153
branch: feat/5149-discover-biggest-first
title: "feat(discover): biggest places first nationwide, websites before searches, and an honest ETA"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 0f30d8d3c496cd9ebc1e889a850c751be2df22b0
verdict: approve-with-nits
---

# PR Review: feat(discover): biggest places first nationwide, websites before searches, and an honest ETA

Self-review by the agent that wrote the change.

## Summary

A Discover run started from the page works by size across every state, reads websites before spending YouTube searches,
and leaves out places under 10,000 people. The page counts places that need a new channel separately, and its ETA no
longer grows as the list empties.

## 🔴 Blocking

None found. The four scans (secrets, fabricated data, personal data, destructive changes) found nothing.

## 🟡 Worth knowing

- No full run has used the new order yet. The order, the website-only phase and the size bands are covered by unit
  tests, and the SQL was run against the local warehouse.
- The 200 searches a day behind the ETA is a constant. It must change if a YouTube key is added.
- A page launch under "All states" or "Priority" no longer searches school or special districts. The command still can.

## Nits

- `--launch-only` has no effect with `--order largest-first`.
- The page's total for "All states" still includes places under 10,000, so its bar will stay low.

## Checks

- Scraper Discover tests 200 passed; batch-jobs tests 47 passed; ETA tests after the cap 20 passed; vitest 10 passed;
  `tsc` clean.
- Old and new place lookup returned the same rows for Rhode Island and Delaware cities.
