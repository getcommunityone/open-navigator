---
pr: 5561
branch: feat/5560-home-address-tracts
title: "feat(privacy): show a private home by its Census area, never its address"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: c85459e86573219c1420230b5aa2f914cca1cb81
verdict: approve-with-nits
---

# PR Review: show a private home by its Census area, never its address

## Summary

Nothing stored changes. A private home's address is hidden where the site reads it, and its Census block group is shown
instead. The reviewer checked this on a private copy of the local warehouse, never on the warehouse itself.

- **Stored rows:** after the first step below, all eight tables checked had 0 rows gone and 0 added.
- **What is served:** no id, slug, label, geocode query or exact point of a place the rule calls a home, in either publish
  mode.
- **What still shows an address:** some headlines and sentences the API's filter misses, as on `main` today. Counts are under
  Findings.

The reviewer fixed five things: two gaps in the home rule, two ways an address could still get out, and leftover street
numbers in sentences.

## Scope of Change

83 files.

- **dbt:** the home rule (`stg_places__home_address`), `event_place_home`, `event_decision_home`, and the public views in
  `macros/served_home_area.sql`.
- **Python:** the words (`core_lib.privacy.home_area`), the Census lookup (`ingestion.geocode.home_tracts`), the nightly
  meeting-places job, the weekly email and topic alerts.
- **API:** `api/home_words.py`, `api/home_places.py`, the decisions map, near home, alerts, reel map and search-engine pages.
  `/api/geocode/address` (#5644) is identical to `main`.
- **Web:** the decisions map and near home.
- **Docs:** `meeting-mentions.md`, `privacy-and-data-ethics.md`.

**Changed in review**

| Commit | What it fixes |
| --- | --- |
| `446841005` | A street said without its "Street" ("12 Example Park") counted as a public place, and so did a short-term rental: 50 more places are now homes |
| `446841005` | 2 decisions' subject ids still spelled a home's address, and the decision timeline's side labels skipped the address filter (they do on `main` too) |
| `71543c081` | 26 texts kept the end of the address, as in "tract 9.02 7800 South" |
| `7d0e40a1b` | Tests for two guards that nothing tested, and the docs page |
| `ffff88ae3` | Current `main` (`9a5c316ff`) merged in, with no conflicts |

## CI Status

Not run on these commits: they haven't been pushed. The checks were green on the last pushed commit, `81e5bfa20`, which has
the old design. Wait for the required checks on the new head before merging.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

1. **Some sentences still give a home's address, as on `main` today.** All 2,313 decisions that mention a home's house number
   were asked for through the API. 102 statements and 32 headlines still held one, and a few summaries and side views did
   too. On the map, 29 approximate pins have such a headline. Most of these texts say the place is a business, or give the
   street without a word like "Street". This PR makes none of them worse. It needs its own issue.
2. **`public.event_decision` holds the text as read:** 1,208 decisions have a home's address in the headline or statement.
   The API hides most of them when it answers. A program that reads the database directly sees them all, as today.
3. **Ask the owner about the block group before merging.** A comment on #5560 (2026-12-30) says a reader should see the block,
   or the tract when the block has fewer than 10 homes, and to check before serving a block group label. A comment on #5636
   records a "yes" and says that work starts after this PR.

### 🔵 Nits

- `dbt_project/macros/mask_home_places.sql` holds only a comment, and nothing calls it. It should go before the merge.
- 9 places are served with their address because one meeting gives it twice, once as a public place ("the old school"). 7
  place labels come from them.
- About 6 of 60 sampled sentences read badly. In 2 of them the filter had hidden something that isn't an address.
- An office suite with no other clue is treated as a home. That is the safe side.
- Two new `ruff` notes follow the `Optional` style their files already use.

## Neutrality and privacy

- **Every faith alike:** church, mosque, synagogue, temple, gurdwara, and place or house of worship are all public places. A
  street named Church or Temple is still a street. Tests cover both.
- **No area beside a private person's name,** and none when a sentence gives several addresses. Tests cover both.
- **A home's id is random** and has no digits, so it can't be found by trying known addresses.
- **Quotes** keep "(address removed)", because they are the speaker's own words.
- **Near home and alerts** give no distance for a home: 0 of 215 and 0 of 1,066 approximate results had one.
- **Logs** no longer hold an address, or a geocoder link that contains one.
- No secrets, made-up figures or real people's details are in the diff. Tests use made-up names and addresses.

## Verification

**Stored rows (A).** Every hook, macro and statement was read. They only create tables, add a column or insert new rows. The
Census step was run with a stand-in geocoder: 496 rows added, none of the 25,515 existing rows changed, and a second run
added nothing.

**What is served (B).** The two publish modes gave identical rows in all six views. A numbered place with no answer yet isn't
served.

**Pins (C)**

| | Today | After step 1 |
| --- | --- | --- |
| Map points | 4,028 exact | 3,997: 755 exact, 3,242 approximate |
| Points dropped | | 31, because the lookup matched another state |
| Decisions on the map | 1,643 | 1,625 |

- All 3,242 approximate points are inside their own block group.
- 413 points hold several homes. The map draws one dot for each point and lists every decision in it.
- An approximate point is a median of 0.43 miles from the home. 90% are within 1.65 miles.
- No screen-size rule hides the "Approximate location" words. This was read in the code, not seen in a browser.

**Words (D).** 1,503 decisions have a hidden address: 776 name the block group, 400 say "a home (address not shown)" and 327
say "an address (not shown)". Of 60 sampled sentences, about 54 read well. One still held a second address (`0ed3e649`), and
one named an applicant in full (`0078a2a9`). Both come from the filter on `main`. None had a unit number.

**The home rule (E).** Before the fixes, of 40 exact pins, 38 were businesses or public places and 2 were short-term rentals.
Of 40 numbered places with no pin, about 8 looked like homes. Of 40 called a home, 1 looked like a business.

**Tests (F).** 1,507 Python and 178 web tests pass in the related files. 21 behaviours were broken on purpose, one at a time.
A test now fails for each of them.

**Docs (G).** Both pages match the code.

**Build (H).** `dbt compile` of the four models works against the local warehouse, read only. They were built on the private
copy before `main` was merged in again. Contracts and API types regenerate with no difference. `npx tsc --noEmit` is clean.

**Order (I)**

- **After the merge, before step 1:** the API answers from the old views and shows no more than `main` does today.
- **If another dbt run publishes the views before step 1:** they hide every address nobody has checked. The map falls from
  4,028 points to 95 until step 1 runs.
- **After step 1, before step 2:** the figures in the table apply. Homes not looked up yet have no area or pin, unless we
  already had a point for them.

## After the merge

Run step 1 soon after merging: the nightly jobs start at 03:00. Use a clean checkout. `git pull` in the main folder would be
refused, because `api/routes/reel_map.py` and `web_app/src/lib/api.types.ts` have another session's unsaved edits there.

```bash
W=/home/developer/projects/on-5560-review; M=/home/developer/projects/open-navigator
git -C $W fetch origin && git -C $W checkout --detach origin/main
set -a; . $M/.env; set +a
export PYTHONPATH=$(ls -d $W/packages/*/src | paste -sd:)
cd $W/dbt_project
# 1. the home rule, the two home tables and the public views
$M/.venv/bin/python -m hosting.dbt_guard -- run --select event_place_geocoded stg_places__home_address event_place_home event_decision_home
# 2. look up the homes that have no block group yet
$M/.venv/bin/python -m ingestion.geocode.home_tracts --database-url "$NEON_DATABASE_URL_DEV"
# 3. show the areas step 2 found
$M/.venv/bin/python -m hosting.dbt_guard -- run --select event_place_home event_decision_home
```

- `NEON_DATABASE_URL_DEV` is this machine's own database (`localhost:5433`), despite its name.
- **Step 1** rebuilds two views, builds the two new home tables, adds ids to the new `bronze.place_home_id`, and publishes the
  views again. The map may fail for a moment while the views are replaced.
- **Step 2** sends about 476 addresses to the US Census Bureau's geocoder, as the nightly job already does. It only adds rows.
- **Then** update the main folder once its unsaved work is saved, and restart the local API. Until then the old API code puts
  homes at their approximate points without saying so.
- **A dbt run from a checkout with older code publishes the old views again,** addresses included, until the next run on
  current `main`. Merge `main` into other open worktrees before running dbt there.

## Undo

Revert the PR, update the checkout, and run `run-operation publish_public_serving` through `hosting.dbt_guard`. No stored row
was changed, so there is nothing to put back, and the new tables can stay. Tried on the private copy with `main`'s macros: all
4,028 points, 1,724 labels and 24,669 decision places came back unchanged.
