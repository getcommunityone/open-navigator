---
pr: 5561
branch: feat/5560-home-address-tracts
title: "feat(privacy): a private home is shown by its Census area, never its address"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: pending
head_sha: pending
verdict: pending
---

# PR Review: a private home is shown by its Census area, never its address

**Not reviewed yet.** The PR was redesigned on 2026-12-29, so the earlier review and its verdict no longer apply. The
author wrote what follows. A reviewer still has to read the diff, finish the findings and set the verdict.

## Summary

The first design blanked home addresses in stored rows. The owner said no: nothing in `bronze` or `gold` is removed,
blanked or trimmed. Now every stored row stays as it was, and the address is hidden where the site reads it:

- The public views show a home as a random id, its Census block group and the point in the middle of it.
- Headlines and sentences say "a home in Census block group 2, tract 125.02" in place of "(address removed)".
- Pins, near home and alerts say when a location is approximate.

Merging changes nothing by itself. The owner steps below build two tables and publish the views again.

## Scope of Change

- **dbt:** the home rule (`stg_places__home_address`), `event_place_home`, `event_decision_home`, and the public views in
  `macros/served_home_area.sql`. `mask_home_places.sql` is now only a comment and can be deleted.
- **Python:** `core_lib.privacy.home_area` (the words), `ingestion.geocode.home_tracts` (the Census lookup), the nightly
  meeting-places job, the weekly email and topic alerts.
- **API:** `api/home_words.py`, `api/home_places.py`, the decisions map, near home, alerts, reel map and search-engine pages.
- **Web:** the decisions map and near home.
- **Docs:** `meeting-mentions.md`, `privacy-and-data-ethics.md`.

## CI Status

Not run on these commits: they haven't been pushed. Local results are under Test Coverage.

## Scans (secrets, fabricated data, personal data, destructive data changes)

For the reviewer to run. From the author:

- Test addresses and names are made up.
- `bronze` gets one new table, `bronze.place_home_id`, which is only added to.
- No stored row is updated or deleted.

## Findings

For the reviewer. Known nits from the author:

- "Suite" isn't a business word, so an office suite with no other clue is treated as a home.
- A street name with a business word and no "Street" or "Road" after it can keep a home from being seen as one.
- `public.event_decision` still holds headlines and sentences as they were read. The API hides the addresses when it
  answers, as it did before this PR.

## Question for the owner

The rule keeps an address when its decision's text names a business or public place, even if the address belongs to
someone who only spoke about it. In a sample of 40 kept addresses, 5 were clearly such speakers. **Should the text count
only when the decision is about that address?** Yes would hide about 650 more places. Some of them are real sites.

## What changes for a reader

Measured on a private copy of the 2026-12-29 data.

| Where | Before | After |
| --- | --- | --- |
| Decision map points | 4,028, all exact | 3,997: 771 exact and 3,226 approximate |
| Points dropped | none | 31, because the lookup matched another state |
| Place labels | 1,724 | 1,724, of which 939 say "A home" and its area |
| Decisions with a hidden address | 1,518 said "(address removed)" | 773 name the area, 403 say "a home (address not shown)", 327 say "an address (not shown)" |
| Dollar amounts hidden by mistake | 15 decisions | none |

An approximate point is a median of 0.43 miles from the home, and 90% are within 1.65 miles.

## Speed

Median of 5 runs on the same private copy, old views against new.

| Query | Before (ms) | After (ms) |
| --- | --- | --- |
| Decisions map, everything | 1,957 | 703 |
| Decisions map, Alabama | 1,435 | 1,070 |
| Decisions map, one area | 1,519 | 930 |
| Near home, decisions | 1,639 | 620 |
| Alerts | 2,427 | 633 |
| Reel map, one meeting | 1.5 | 2.5 |
| Policy question | 49 | 56 |
| Decision page | 0.5 | 0.9 |
| Decision thread | 86 | 71 |
| Finding the areas for the words, 500 decisions | new | 2.1 |

## Repo-Rule Compliance

| Rule | Status |
| --- | --- |
| Issue first, docs with the change | Yes: #5560, `meeting-mentions.md`, `privacy-and-data-ethics.md` |
| `bronze` keeps source records whole | Yes |
| Every faith treated alike | Yes |
| Keys and contracts | Primary and foreign keys on both new tables; contracts regenerated |
| Map key names every colour and shape | Yes: the dashed outline and the "more than one theme" colour |

## Test Coverage

Run locally on 2026-12-30, on throwaway Postgres clusters or without a database, never on the warehouse. Only the test
files for what changed; the full suites are left to GitHub.

- 568 Python tests pass:
  - 56 for the home rule, the two tables and the public views, run as the project's own SQL.
  - 6 run the map, near home, alert and reel map queries on those views, with old and new views.
  - 506 for the words, email, alerts, search-engine pages, contracts, the Census lookup and the nightly job.
- 163 web tests pass, including homes that share a point and the map key.
- `npx tsc --noEmit` passes.
- dbt ran the four home models and their 13 data tests on a private copy; all passed. A start hook failed there because
  the copy's `event_decision` isn't partitioned, as the real one is.

Not checked: the decisions map and near home in a browser. The local database doesn't have the new views yet.

## Owner steps after the merge

Run from `~/projects/open-navigator`. All of it changes only this machine's database. Step 2 sends 435 addresses to the
US Census Bureau's geocoder, as the nightly job already does.

```bash
cd ~/projects/open-navigator && git checkout main && git pull && set -a && . ./.env && set +a
# 1. the home rule, the two tables and the public views
(cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard -- run --select event_place_geocoded stg_places__home_address event_place_home event_decision_home)
# 2. block groups for the 451 homes not looked up yet
.venv/bin/python -m ingestion.geocode.home_tracts --database-url "$NEON_DATABASE_URL_DEV"
# 3. show the areas step 2 found
(cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard -- run --select event_place_home event_decision_home)
```

Then restart the local API. `NEON_DATABASE_URL_DEV` is this machine's own database (`localhost:5433`), despite its name.
Until step 1 runs, the site works as before, except that a hidden address reads "an address (not shown)".

Step 1 was run with dbt on a private copy, and gave these counts. Step 2 was tried there with a stand-in for the Census
geocoder, so no address was sent. Step 3 repeats part of step 1.

| Table or view | Rows after step 1 |
| --- | --- |
| `gold.event_place_home` | 98,167, of which 12,895 are homes and 8,640 of those have an area |
| `bronze.place_home_id` | 11,390 |
| `gold.event_decision_home` | 12,840 |
| `public.event_decision_home` | 1,270, of which 887 have an area |
| `public.event_place_geocoded` | 3,997, of which 3,226 are approximate |
| `public.decision_place_label` | 1,724, of which 939 are approximate |
| `public.event_decision_place` | 24,634 of 24,669 |
| `gold.event_place`, `gold.event_decision` | unchanged: 98,167 and 12,840 |

## Undo

Revert the PR, pull, and run `run-operation publish_public_serving` through `hosting.dbt_guard`. No stored row was
changed, so there is nothing to put back. The new tables can stay. Tried on the private copy with `main`'s dbt project: the
4,028 points, 1,724 labels and 24,669 decision places came back.

## Verdict

Pending: for the reviewer.
