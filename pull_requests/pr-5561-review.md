---
pr: 5561
branch: feat/5560-home-address-tracts
title: "feat(privacy): show a private home by its Census area, never its address"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: ac5f5375e58b3a972c5466d868acf2b439f6e04e
verdict: approve-with-nits
---

# PR Review: show a private home by its Census area, never its address

## Summary

Nothing stored changes. A private home's address is hidden where the site reads it, and its Census tract is shown
instead. The reviewer checked this on a private copy of the local warehouse, never on the warehouse itself.

- **Stored rows:** after the first step below, all eight tables checked had 0 rows gone and 0 added.
- **What is served:** no id, slug, label, geocode query or exact point of a place the rule calls a home, in either publish
  mode.
- **What still shows an address:** some headlines and sentences the API's filter misses, as on `main` today. Counts are under
  Findings.

**Why the tract, and not the block group:** the owner's rule (#5636, and the comment of 2026-12-30 on #5560) names a block by
its bounding streets only when it has 10 or more homes and we know those streets. Every other home shows its tract. We hold
no street names yet, so today that is every home, and nobody has approved a block group label. The rest stays in #5636.

The reviewer changed the area to the tract, and fixed eight other things. They are listed below.

## Scope of Change

81 files.

- **dbt:** the home rule (`stg_places__home_address`), `event_place_home`, `event_decision_home`, and the public views in
  `macros/served_home_area.sql`.
- **Python:** the words (`core_lib.privacy.home_area`), the Census lookup (`ingestion.geocode.home_tracts`), the nightly
  meeting-places job, the weekly email and topic alerts.
- **API:** `api/home_words.py`, `api/home_places.py`, the decisions map, near home, alerts, reel map and search-engine pages.
  `/api/geocode/address` (#5644) is identical to `main`.
- **Web:** the decisions map and near home.
- **Docs:** `meeting-mentions.md`, `privacy-and-data-ethics.md`, `site-navigation.md`.

**Changed in review**

| Commit | What it fixes |
| --- | --- |
| `446841005` | A street said without its "Street" ("12 Example Park") counted as a public place, and so did a short-term rental: 50 more places are now homes |
| `446841005` | 2 decisions' subject ids still spelled a home's address, and the decision timeline's side labels skipped the address filter (they do on `main` too) |
| `71543c081` | 26 texts kept the end of the address, as in "tract 9.02 7800 South" |
| `7d0e40a1b` | Tests for two guards that nothing tested, and the docs page |
| `e619a5337` | A home is shown by its tract. No public view, answer or contract holds its block group |
| `e619a5337` | `meeting_place_tract` gave a home its block group, and its own dbt test forbids that. The nightly build would have failed. The first review missed it. The model is `main`'s again |
| `e619a5337` | The decisions map listed a decision twice when it is about two homes at one point, and counted it twice |
| `6403e81fe` | The decisions map asked for 1,000 of about 2,200 pins, as `main` does. Its busiest dot said 42 decisions instead of 95. It now asks for all of them |
| `612765063` | Current `main` (`1af1c1681`) merged in, with no conflicts |
| `8e1f6a105` | The third round, below |

**Third round (three more reviewers, 2026-12-30)**

| Finding | What changed |
| --- | --- |
| 🔴 The tract stood beside a private person's name when the name was in the decision's other sentence, or in a map popup | The name becomes "a person" in every text of a decision whose area the answer gives, and "[name]" in a quote. The same holds for place labels and approximate pins |
| 🔴 Opening most dots on the decisions map crashed the page (on `main` too) | The vote record is an object; it now reads "5–2 vote" |
| With older views, the API gave homes' exact points as exact, and said nothing | It leaves out every numbered place there, and logs a warning |
| A numbered text the rule didn't recognise was served as "not a home" | It has no answer, and the views leave it out: 353 readings |
| One address could be public in one meeting and a home in another | One answer per address and city |
| Businesses were called "a home" | "An address" unless the record says home. More business words count: dispensary, billboard, cell tower, event venue and others |
| Each rebuild took six public views away until the run ended | A post-hook points them at the new table first. A test rebuilds each one |
| The Census step saved "no tract" for addresses the service never answered, and sent addresses with no shapes to match | Only answered addresses are saved. It stops when most of a batch has no answer, and asks nothing without the shapes |
| Four behaviours could break with no test failing | Each has a test |
| An answer written while the areas couldn't be read was cached | It is sent `no-store`, and the response cache now honours that |
| The weekly email named a private person beside the area (found after GitHub failed on that email's old test table) | The name becomes "a person" there too. The test now has a name in that line |

## CI Status

Pushed on 2026-12-30. Merge only when every required check is green on the newest commit.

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

### 🔵 Nits

- `dbt_project/macros/mask_home_places.sql` holds only a comment, and nothing calls it. It can be deleted.
- A sentence that ends with a name loses its full stop ("… the permit for a person").
- The all-states map's answer is now 1.2 MB instead of 0.5 MB. The API gives at most 5,000 pins, and there are 2,208 today.
- 9 places are served with their address because one meeting gives it twice, once as a public place ("the old school"). 7
  place labels come from them.
- About 6 of 60 sampled sentences read badly. In 2 of them the filter had hidden something that isn't an address.
- An office suite with no other clue is treated as a home. That is the safe side.
- Two new `ruff` notes follow the `Optional` style their files already use.

## Neutrality and privacy

- **Every faith alike:** church, mosque, synagogue, temple, gurdwara, and place or house of worship are all public places. A
  street named Church or Temple is still a street. Tests cover both.
- **No area beside a private person's name,** anywhere in one answer, and none when a sentence gives several addresses. Tests
  cover both. Read on 1,082 real texts: 27 named a private person, and none still does beside an area. Two read oddly
  ("the former Econo a person"), where the filter had already cut a business's name.
- **A home's block group is never served.** None was found in the six home views, the API's answers or the contracts, and tests
  check it. In `public.meeting_place_tract` a home has a tract and no block group, as on `main`. Reels, near home, alerts and
  the weekly email don't use a home's block group.
- **A home's id is random** and has no digits, so it can't be found by trying known addresses.
- **Quotes** keep "(address removed)", because they are the speaker's own words.
- **Near home and alerts** give no distance for a home: 0 of 202 and 0 of 926 approximate results had one.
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

- All 3,242 approximate points are inside their own tract, and none is at the home's own point. The same rule was tried on all
  85,184 US tracts we hold: every point was inside.
- 739 tracts have a pin, and 360 pins hold several homes. The busiest holds 95 decisions. The page now gets
  all of them, and the popup scrolls and lists each one once. It draws 910 dots for the whole country, from a 1.2 MB answer.
- An approximate point is a median of 0.72 miles from the home. 90% are within 2.46 miles.
- No screen-size rule hides the "Approximate location" words. This was read in the code, not seen in a browser.

**Words (D).** 1,503 decisions have a hidden address: 777 name the tract, 399 say "a home (address not shown)" and 327 say "an
address (not shown)". The area is given when all of a decision's homes are in one tract: 896 decisions, against 890 with one
block group. 105 sentences were read over the two rounds. Most read well. One still held a second address (`0ed3e649`), and one
named an applicant in full (`0078a2a9`). Both come from the filter on `main`.

**The home rule (E).** Before the fixes, of 40 exact pins, 38 were businesses or public places and 2 were short-term rentals.
Of 40 numbered places with no pin, about 8 looked like homes. Of 40 called a home, 1 looked like a business.

**Third round.** 81 database, 547 and 183 Python and 93 web tests pass (the two Python runs share files), and `npx tsc --noEmit`
is clean. The counts in (A) to (E) are from the first two rounds; step 1 gives the new ones.

**Tests (F).** 1,511 Python and 180 web tests pass in the related files, after `main` was merged in. 31 behaviours were broken
on purpose over the two rounds, 10 of them for the tract. A test now fails for each.

**Docs (G).** The three pages match the code.

**Build (H).** `dbt compile` of the four models works against the local warehouse, read only. They and `meeting_place_tract` were
built with their tests on the private copy after the merge: 45 passed, 0 failed. Contracts and API types regenerate with no
difference. `npx tsc --noEmit` is clean.

**Order (I)**

- **After the merge, before step 1:** an API on the new code leaves out every numbered place, so the map shows about 95 points.
- **If another dbt run publishes the views before step 1:** they hide every address nobody has checked. The map falls from
  4,028 points to 95 until step 1 runs.
- **After step 1, before step 2:** the figures in the table apply. Homes not looked up yet have no area or pin, unless we
  already had a point for them.

## After the merge

Run step 1 straight after merging. Use a clean checkout. `git pull` in the main folder would be
refused, because `api/routes/reel_map.py` and `web_app/src/lib/api.types.ts` have another session's unsaved edits there.

```bash
W=/home/developer/projects/on-5560-review; M=/home/developer/projects/open-navigator
git -C $W fetch origin && git -C $W checkout --detach origin/main
set -a; . $M/.env; set +a
export PYTHONPATH=$(ls -d $W/packages/*/src | paste -sd:)
cd $W/dbt_project
# 1. the home rule, the two home tables and the public views
$M/.venv/bin/python -m hosting.dbt_guard -- run --select event_place_geocoded stg_places__home_address event_place_home event_decision_home
# 2. look up the homes that have no tract yet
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
