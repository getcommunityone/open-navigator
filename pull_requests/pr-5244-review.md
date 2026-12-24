---
pr: 5244
branch: fix/4839-loc-names-full-load
title: "fix(places): name towns, and leave out headings from another state (#4839)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 0a96f16cc4c258c848ec1dd827f1eabea10e31ae
verdict: approve-with-nits
---

# PR Review: fix(places): name towns, and leave out headings from another state (#4839)

## Summary
The full Library of Congress run is in, towns now get a name, and a name from another state is refused.

## Checked
- Built locally: 28 of 28 steps passed. `place_loc_name` went from 171 rows to 17,364 with the old rules, then 20,085 with
  the new ones: 44 cities and counties fewer, 2,765 towns more.
- Read by eye: two random samples (14 places, 12 towns), all right. The 48 names that didn't fit their state's usual form
  were listed first: nearly all were another place's record, and "Ohkay Owingeh, New Mexico", which writes the state out,
  is kept.
- The unit test holds the wrong country, the written-out state, "St." against "Saint", two towns sharing a code and a
  mixed-up township.
- 14 loader tests pass, including one retry after a dropped connection and none after a 403.
- ODCS contracts: no change.

## Findings
### Blocking
None.
### Nits
- A city or county whose name differs from its heading is kept, because most of those are right ("Barrow" for Utqiagvik). A few
  are probably wrong, such as Catherine, Alabama, which gets "Cooks Springs (Ala.)".
- The state abbreviations in the model are only as good as the Library of Congress's own habits; a new form would drop
  a name, not add a wrong one.

## Verdict
**approve-with-nits**
