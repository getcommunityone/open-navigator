---
pr: 5846
issue: 5841
branch: feat/5841-reels-near-levels
title: "feat(reels): clips by block, neighborhood, ZIP or town"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: 4ad8118eecaead11d2360f78f365c9ac87c6a7ba
verdict: approve-with-nits
---

# PR 5846: clips by block, neighborhood, ZIP or town

## Summary
My block in Reels was empty nearly everywhere because it read only the places tagged in 2 clips. A new table says which clips are about each block, neighborhood, tract and ZIP, and a new route lists them and counts every level.

## Scope of Change
Two dbt marts, one macro, one SQL test, `POST /api/reels/near`, contracts, web types and `reels-design.md`. No screen change (#5624).

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The two tables are not built in the local warehouse yet, because the nightly backup holds the build lock. Until they are, the route answers 503; nothing on screen calls it.
- The compiled query took 92 seconds on a busy machine. It runs once a night.

## Rules checked
- Privacy: the reader's area is in the body only, and is not logged, traced, cached or returned; the tests check each. An error logs its type only. A home has a block or block group row only where the site already names that block, and `tests/reel_area_homes.sql` fails the build otherwise. The hash is described as an index value, not as protection.
- Town scope: a level with no clip says 0 and is never filled from further out.
- Numbers match: the town level uses the same query as `GET /api/reels?place=`.
- Measured read-only: 135, 189, 282 and 282 clips by level, no duplicate keys. 80 related Python tests pass.
