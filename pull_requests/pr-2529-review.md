---
pr: 2529
branch: fix/2141-thin-side-light
title: "fix(maps): a small sample shows its side in a lighter colour, not grey (#2141)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: claude (coordinator review, replaces the heuristic bot file)
head_sha: 187636350
verdict: approve
---

# PR Review: #2529 lighter colour for small samples (#2141)

## Scans
- **Secrets:** none.
- **Fabricated data:** none. A colour is drawn only from real counts, and only where every meeting that took a side took the same one.
- **Personal data:** none. These are area aggregates.
- **Destructive changes:** none.

## Verified
- Implements the owner's decision (2026-12-08, dated on #2141). Below the floor, `below_floor` gets a light side. `not_validated` and other reasons stay neutral (hatched or grey). A mixed few stays neutral.
- The light colour survives `areaSlotColours`, `countySolid` and `threeColour`. Before this, those collapsed light to full colour, which would have contradicted the key.
- Both keys add one "Lighter" row. This is the only new key entry, and it is drawn only by real thin areas.
- The docs note says it reverses #2275 for small samples.
- 1,852 web tests pass. A visual check on /?map_state=AL shows 3 counties light red. Required CI is green.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
- The lighter red (#DDABA9) is close to the pale tint of the neighbouring states around a drilled state, so it could read as a neighbour. Worth a look on the next polish round.

## Verdict
**approve**
