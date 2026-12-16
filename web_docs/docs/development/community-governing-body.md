---
title: Communities and the government that runs them
description: How each Census community with no government of its own is linked to the town, township or county that governs it, and why the crawler skips communities (#2753).
---

# Communities and the government that runs them

Decision of 2026-12-09, issue [#2753](https://github.com/getcommunityone/open-navigator/issues/2753).

## The problem

About 12,800 of our places are Census communities: census-designated places (Census FUNCSTAT `S`), the
"balance" of a consolidated city (`F`, such as the Nashville balance), and inactive places (`I`, `N`). They have no
government of their own. Arlington, Virginia is one: Arlington County governs it. Dover, Massachusetts is the
village inside the Town of Dover.

`jurisdictions.is_government` already marked them false (#2577), but the crawler planned them and videos were filed
on them. On 2026-12-09, 38 such places held videos, some of them for the wrong town (Dover's include Sherborn
selectmen meetings; the Tuckahoe, NY community's are very likely the Village of Tuckahoe).

## The rule

`intermediate.int_jurisdiction_governing_body` gives each place with no government a governing body, and
`jurisdictions.governing_jurisdiction_id` / `governing_basis` serve it:

1. **Town or township first.** If an active town or township (Census county subdivision, FUNCSTAT A/B/C) holds at
   least half of the community's area, it governs (`governing_basis = 'town_or_township'`). That covers New
   England, New York, New Jersey, Pennsylvania and the Midwest township states.
2. **Otherwise the county** that holds most of its area (`'county'`). Arlington, VA → Arlington County;
   Marion, OR → Marion County.
3. **A county subdivision with no government** goes to its county: the first five digits of its 10-digit GEOID.
4. **Merged city-counties live on the city record** (#2777, owner 2026-12-09: "people looking for Metro Nashville"
   don't look for Davidson County). Census splits a merged government into a consolidated county (FUNCSTAT `C`) and a
   "balance" place (`F`). The balance place is the government's home: `is_government` is true, it has no governing
   body, and its meetings stay on it. The county, and any place that would have gone to the county, points to it
   (`governing_basis = 'consolidated_city'`). That covers Nashville, Louisville, Indianapolis, Augusta, Athens,
   Butte and Greeley County, KS.
5. **Governments Census doesn't mark active** (#2763): every state, and the District of Columbia, whose
   county-equivalent is FUNCSTAT `F` and whose place is `N`. States count as governments by type; DC is a reviewed row
   in the seed `jurisdiction_government_override`, shown as "Washington, DC (District of Columbia)". Washington's place
   record points to it.
6. **Counties with no government** (#2763, 2026-12-15): a county whose FUNCSTAT is not A/B/C (and isn't a reviewed
   override) goes to the active city or town with the same area, where each covers at least 90% of the other
   (`governing_basis = 'same_area_city'`). That covers Virginia's independent cities, whose county-equivalent
   (FUNCSTAT `F`) duplicates the city record (`manassas_51683` → `manassas_5148952`), and Nantucket County → the Town
   of Nantucket. A county with no same-area city or town is governed by its towns and the state (Massachusetts'
   abolished counties such as Franklin, and Connecticut's counties). Its `governing_jurisdiction_id` is null and
   `governing_basis = 'none'`, in the intermediate model and in `jurisdictions`. Decisions filed on such a county move
   to its same-area city, as they do for a town or a merged city-county (`int_civic__decision_place`). The place page
   says "Manassas is governed by Manassas city" and explains the shared area behind the ⓘ.
7. **Neither exists** (Alaska's unorganized borough): both columns are null.

### Plain names

A Census name that readers wouldn't search for gets a reviewed plain name in the seed
`jurisdiction_display_name_override`, used as `display_name` and added to `search_text`: "Nashville (Metro Nashville
and Davidson County)" in place of "Nashville-Davidson metropolitan government (balance)", and "Honolulu (City and
County)" in place of "Honolulu County".

Areas come from the Census 1:500k cartographic boundaries in `staging.stg_census_boundary` (layers `place`,
`cousub`, `county`), loaded by `python -m ingestion.census.boundaries`. The county-subdivision layer was added for
this rule.

Result on 2026-12-09: 4,473 places go to a town or township, 28,313 to a county (most of them statistical county
subdivisions in states without town governments), and 69 to a merged city-county's city record.

Why a town before the county: in states with town governments, the town board runs the community's local
business (zoning, roads, meetings), and the county does less. Where a township shares the job with the county (the
Midwest), the intermediate model also keeps `county_jurisdiction_id`, so a page can name both.

## What changes

- **Crawler:** `fetch_batch_plan_jurisdictions` (the plan behind
  `youtube_run_priority_states_last_n.sh`) skips places with FUNCSTAT S, F, I or N. Their governing town or county
  is crawled instead.
- **Served data:** `public.jurisdictions` has the two new columns. The governing id is checked by a dbt
  relationships test, not a database foreign key, because a foreign key from the table to itself breaks dbt's table
  swap.

## Videos moved off communities (#2761)

On 2026-12-09, 5,361 videos filed on places with no government were re-filed through the reviewed override seed
(`youtube_channel_attribution_override`, issue 2761) and the `repair_youtube_channel_attribution` run-operation:

- **Whole channel** when the channel belongs to one government and all its videos sat on the community (Granby, Milford,
  New Milford, Nantucket, Acushnet, Belmont, Tuckahoe → the Village of Tuckahoe, Manassas → the City of Manassas).
- **Per video** on shared channels, by the one town the title names: Dover-Sherborn TV (Dover 181, Sherborn 342),
  Frontier Community Access TV (Deerfield, Conway, Whately, Sunderland), Capital Community Media (Salem, Marion
  County). A title naming both towns, none, or no title at all is served with no place (769 videos), because we
  can't show which town it belongs to.
- **Stays:** Nashville and the other merged city-counties (their city record is the government's home, rule 4);
  Amelia, OH (the village's own meetings before it dissolved in 2020).
- **Owner decisions, 2026-12-09:** Arlington, MA's high-school channel → the Arlington school district (162 videos);
  the City of Helena channel filed on Helena Valley, MT → the City of Helena (28).
- **Owner decisions, 2026-12-09 (continued):** Bridgeport, MI's citizen channel, by title: school board meetings → the
  Bridgeport-Spaulding school district (70), Township Board and DDA meetings → Bridgeport Charter Township (74), and the
  channel default → the township. The Access Government archive's Callicoon videos, by title: Town of Callicoon (17),
  Town of Delaware (1), Sullivan County Legislature (2); Callicoon hamlet itself lies in the Town of Delaware. The DC
  channel → `district_of_columbia_11001` (7).
- **Little Rock, AR (#3451, 2026-12-13):** two channels filed on the City of Little Rock are not the city's. The
  Convention & Visitors Bureau channel (tourism shorts) moves to no place; the Little Rock School District channel, and
  four of its videos with no channel id, move to `little_rock_school_district_0509000`. The city's own Board of
  Directors recordings are not in the catalog yet.

Per-video rows may have an empty `channel_id` when bronze holds none for the video.

## Not yet

- Community pages that say "Arlington is part of Arlington County" and show its meetings:
  [#2762](https://github.com/getcommunityone/open-navigator/issues/2762).
- Counts for the counties rule (#2763) after the owner's rebuild: how many counties get `same_area_city` and how many
  `none`.
- Free hosted websites for communities, and for governments with no website:
  [#2754](https://github.com/getcommunityone/open-navigator/issues/2754).
