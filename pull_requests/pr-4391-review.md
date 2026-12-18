---
pr: 4391
branch: fix/4281-food-pantry-evidence
title: "fix(dbt): list a place as a food pantry only when its record says so"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent review against .claude/review-rubric.md)
head_sha: 644a3d0718540a58635ca7189cb6f542558ab682
verdict: approve-with-nits
---

# PR Review: list a place as a food pantry only when its record says so

## Summary

Closes #4281 (HELP-11.1). Feed America's catch-all `food-pantries` category no longer makes a hospice, dialysis center,
apartment block or supermarket a food pantry: alone, it needs a web page of the listing's own or a name that says food
(`name_says_food`). A point Feed America shares across different street numbers (the ZIP middle) is no longer served
as a location; it only places the row in its city and county (`placed_by = 'zip_center'`).

## Checked

- **No fabricated data:** a shared point is withheld rather than shown as a location, so no distance is computed to a
  ZIP middle. The geocoded point from the Census batch geocoder takes its place when the address matched (4,431 of 4,897).
- **Transformations in dbt:** the rule is a macro and SQL in staging and the mart; no Python logic. Bronze keeps every
  listing.
- **Keys and contract:** `homeless_resource` keeps its primary key; `accepted_values` on `placed_by` adds
  `zip_center`; the ODCS contract is regenerated.
- **Downstream:** `dbt ls --select homeless_resource+` is care_location, hospital_ed_time and place_meeting_mention;
  all rebuilt locally, 59 tests passed. `place_meeting_mention` 2,910 → 2,732 rows (links to dropped non-food rows);
  the other two unchanged.
- **Neutrality:** the name rule is about food words only; a church's pantry ("St. Mark's Food Pantry") is kept the
  same as any other, and no faith is inferred.
- **Docs:** `web_docs/docs/data-sources/homeless-resources.md` gives the rule, the new counts and `zip_center`.

## Nits

- `is_shared_point` is computed for every HSDS source, but only Feed America rows use it. Harmless; a second HSDS feed
  would want its own check before reusing it.
- The name list is English only; Spanish names ("despensa", "banco de alimentos") without a web page are dropped. Worth
  a look if the rows lost in a Spanish-speaking area show it.
- Production is unchanged until the owner's next publish.
