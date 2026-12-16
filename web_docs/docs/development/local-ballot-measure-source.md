---
title: Local ballot measure source
sidebar_label: Local ballot measure source
description: Which source gives us local ballot measures (first topic, water fluoridation) with terms that allow our use, what each candidate covers, and the source we start with (#1275).
---

# Local ballot measure source

**Issue:** [#1275](https://github.com/getcommunityone/open-navigator/issues/1275). **Status:** decision recorded
2026-12-16. Nothing is loaded yet.

## The gap

Statewide measures are covered: the NCSL Ballot Measures Database export feeds `ballot_measures` and the stories'
"Voters decided" screen ([Statewide ballot measures data](ballot-measures-data.md)). Water fluoridation, though, is
almost always decided **locally**, by a city, a county or a water or community services district. On 2026-11-27 none of
our ballot tables held a fluoridation measure (#1275). Meeting readings can't stand in: `topic_meeting_lean.outcome`
folds "sent to a referendum" into `tabled_or_deferred`.

## Candidates

| Source | What it covers | Terms | Fit |
|---|---|---|---|
| [California Elections Data Archive (CEDA)](https://www.sos.ca.gov/elections/county-city-school-district-ballot-measure-election-results), California State University, Sacramento with the Secretary of State | Every county, city, school and community college district measure in California, with vote totals and measure text, one file per year since 1995. Each year's report is finished in July for the year before. | Listed as open access on the [Sacramento State repository](https://scholars.csus.edu/esploro/outputs/99257830890201671), with a codebook and a spreadsheet. A reuse licence isn't stated there. | **Best first source.** One official, structured, statewide file of local measures. It does not cover special districts. |
| State and county election offices' official results | Every local measure, with certified totals. | Public records. | Complete but scattered: one format per county. Use it to fill a named gap, not as the bulk source. |
| [Call the Map](https://www.callthemap.com/results/data) | 2026 ballot measure results by county, CSV and JSON. | CC BY 4.0. | Clear licence, but one year and county-level only. Useful to check 2026 results. |
| [League of Oregon Cities local elections data](https://data.orcities.org/Elections-Data/Local-Government-Elections-Data-1997-2017/upp2-hpgd/data) | Oregon city, county and district measures, 1997–2017. | Public domain. | Stale (last updated 2018) and one state. |
| NCSL Ballot Measures Database | Statewide measures only. | Already used for statewide measures. | Doesn't cover local fluoridation votes. |
| [Ballotpedia](https://ballotpedia.org/Ballotpedia:Buy_Political_Data) | The widest local coverage, including fluoridation pages. | Local data is sold by custom quote, and automated collection isn't allowed. | **Cite and link only** (AGENTS.md "Scraping"). Never scraped. |
| Advocacy sites' vote lists (for example, anti-fluoridation groups) | Scattered tallies, often reposted. | Mixed, and the selection takes a side. | Not a source. They can point to an official record, which is then the source. |

## Decision

1. **Start with CEDA for California.** It is official, structured and covers every county, city and school district
   measure. A loader (`load_`-style, in `packages/ingestion`) lands each year's file whole in bronze. dbt builds
   `public.ballot_measure` with the contract below, and topic terms (`ballot_measure_topic_term`) tag fluoridation
   measures. Before the first load, the Institute for Social Research's reuse terms go on this page. If they don't
   allow reuse, CEDA is cited and linked rather than loaded, and the official county results take its place.
2. **Fill named gaps from official county or state results.** When a fluoridation vote outside California matters to a
   story, take it from that election office's certified results, with the URL. Never enter a measure by hand without a
   cited official source.
3. **Ballotpedia is cited, never collected.**
4. **Call the Map (CC BY 4.0)** may cross-check 2026 results, with attribution.

Why this order: one official bulk file beats many hand-picked records for coverage and for proof. A one-state pilot
shows how many fluoridation measures the data actually holds before the chart is built out to other states.

## Contract (from #1275)

`public.ballot_measure`, one row per measure per election. PK `measure_id`.

| Column | Type |
|---|---|
| `measure_id` | text (PK) |
| `title` | text |
| `state_code`, `state` | text |
| `jurisdiction_id` | text, FK → `jurisdictions`, nullable when the district isn't a jurisdiction we hold |
| `election_date` | date |
| `outcome` | text: `passed` or `failed` |
| `yes_votes`, `no_votes` | integer |
| `source_url` | text |

API, added with the data: `GET /api/topics/{topic}/ballot-measures?state=`.

## Still to do

- Record CEDA's reuse terms (from Sacramento State's Institute for Social Research) on this page.
- The loader and its tests; then the dbt model with PK/FK in `schema.yml`.
- Fluoridation terms in `ballot_measure_topic_term`; the chart in #1274's components.
