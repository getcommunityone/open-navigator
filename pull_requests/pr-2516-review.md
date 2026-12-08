---
pr: 2516
branch: fix/2515-callout-public-officials
title: "fix(maps): drilled callout shows public and officials for/against in colour; state rows only on the state (#2515)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: claude (coordinator review, replaces the heuristic bot file)
head_sha: 4cafe77be
verdict: approve
---

# PR Review: #2516

## Scans
- Secrets: none.
- Fabricated data: none. The counts come from /places for each side, and a side that isn't read says 'not read yet', never 0.
- Personal data: none. The counts are meetings, with no names.
- Destructive changes: none.

## Verified
- The second /places request reuses the same query key as the map's own query for the side in view, so it adds one request per drilled state.
- The callout's state rows (p.kpis) are hidden under a hovered county, which fixes the scope-label mismatch (web_app/CLAUDE.md).
- A visual check on /?map_state=AL against the local API shows both rows in colour. 154 home tests pass, tsc is clean, and CI is green.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
None.

## Verdict
**approve**
