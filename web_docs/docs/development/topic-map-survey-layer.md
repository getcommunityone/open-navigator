---
title: Topic map survey layer - what a representative sample of residents reports
description: The owner's decision to add a Survey option to the topic maps' Compare menu, the one measure picked per topic (CDC PLACES county, Census Household Pulse state), the terms read, the release and period, why each was picked or rejected, and the tables that serve it.
---

# Topic map survey layer

Issue: [#3112](https://github.com/getcommunityone/open-navigator/issues/3112). Decided by the owner 2026-12-10.
The ZIP-area follow-up is [#3117](https://github.com/getcommunityone/open-navigator/issues/3117).

The topic maps' Compare menu reads only what was said or voted at public meetings. People who speak are a
self-selected group, not a sample of residents ([topic place rankings](topic-place-rankings.md), "What this is not").
The owner wants a **Survey** option drawn from free, professionally run surveys, so a reader can see what a
representative sample of residents reports for the same topic and place. Survey covers **experience measures**
(share of adults without health insurance, renters behind on rent), not only for-or-against opinion questions.

State-level **opinion polls** (data centers first) are a separate kind of measure: each state is shaded from its own
poll, with its own wording shown with it. See [state opinion polls](state-opinion-polls.md) (#3444).

Rule: each topic gets one measure, mapped at the **finest level the source reports accurately**. No roll-up, no
substitute state figure. A survey value is never mixed into the meeting share measures or the divergence reading.

## Sources picked

| Topic | Measure | Source | Level | Period |
|---|---|---|---|---|
| access-to-health-care | `cdc-places-2025-access2` | CDC PLACES, County Data, 2025 release | county | BRFSS 2023 |
| jobs-and-workforce | `census-hps-2024c09-income-loss` | Census Household Pulse, Phase 4.2 Cycle 09, Employment Table 1 | state | 2024-08-20 to 2024-09-16 |
| homelessness-and-shelters | `census-hps-2024c09-behind-on-rent` | Census Household Pulse, Phase 4.2 Cycle 09, Housing Table 1b | state | 2024-08-20 to 2024-09-16 |

### Access to health care: CDC PLACES, county

- Dataset: "PLACES: Local Data for Better Health, County Data, 2025 release", data.cdc.gov dataset `swc5-untb`
  (https://data.cdc.gov/d/swc5-untb). Rows last updated 2025-12-04. Fetched 2026-12-10 with a server-side filter
  (`measureid=ACCESS2&datavaluetypeid=CrdPrv`), not the 40-measure file:
  `https://data.cdc.gov/resource/swc5-untb.csv?measureid=ACCESS2&datavaluetypeid=CrdPrv&$limit=50000&$order=locationid`.
- Measure `ACCESS2`: "Current lack of health insurance among adults aged 18-64 years", crude prevalence, percent, with a
  95% confidence interval. Data source BRFSS 2023 plus ACS 2019-2023 (the 2025 release uses 2023 BRFSS for this measure).
- It is a **model-based** estimate (small-area model on BRFSS and ACS), not a direct count. The dataset description
  cautions that "users are cautioned against using these estimates for program or policy evaluations". Shown as
  "modelled estimate" in the key.
- Terms read 2026-12-10 from the dataset's data.cdc.gov metadata: license "Public Domain" (`PUBLIC_DOMAIN`); attribution
  "Centers for Disease Control and Prevention, National Center for Chronic Disease Prevention and Health Promotion,
  Division of Population Health". The CDC's own PLACES pages on www.cdc.gov returned 403 to our client and were not
  retried, so the publisher's suggested-citation wording could not be read; `citation_text` is built from the
  dataset's attribution, title and id and should be replaced if the publisher page is later read.
- Why crude, not age-adjusted: crude prevalence is what residents actually live with; age-adjusted is for comparing
  areas with different age mixes. Both are in the file, only crude is loaded.
- Why picked: the one PLACES measure that is a direct experience of access to care. Rejected for launch: dental visit and
  frequent mental distress (one measure per topic at launch).

### Jobs and homelessness: Census Household Pulse, state

- **Phase 4.2 Cycle 09** (collected 2024-08-20 to 2024-09-16, released 2024-10-03) is the last Household Pulse cycle
  published with state tables. Since the survey moved into HTOPS in 2025, the releases we read publish national, region
  and metro tables only (read 2026-12-10: the September 2026, July 2026, March 2026 and June 2025 releases; the September 2026
  workbooks have one sheet, no state). Cycle 09 is therefore the most recent cycle with state tables (a "US" sheet, one
  sheet per state and DC, and 15 metro sheets). No substitute is made.
- Files (fetched 2026-12-10, once each, from `https://www2.census.gov/programs-surveys/demo/tables/hhp/2024/cycle09/`):
  `employ1_cycle09.xlsx`, `employ1_se_cycle09.xlsx`, `housing1b_cycle09.xlsx`, `housing1b_se_cycle09.xlsx`, and the
  state sample counts in `.../technical-documentation/hhp/Household-Pulse-Survey-State-Level-Quality-Measures_Cycle09.xlsx`.
  Table list page: https://www.census.gov/data/tables/2024/demo/hhp/cycle09.html.
- **Jobs**: Employment Table 1, "Experienced Loss of Employment Income, by Select Characteristics": "Experienced loss
  of employment income in the last 4 weeks (for self or household member)". Universe: total population 18 years and
  older. Value: Yes / (Yes + No) of the published counts of adults ("Did not report" left out). Chosen because it is a
  clean yes/no over every adult, and a higher share reads one way (more lost income). Rejected: Employment Table 2,
  employed in the last 7 days, because retirement and age mix move it more than the job market.
- **Homelessness**: Housing Table 1b, "Last Month's Payment Status for Renter-Occupied Housing Units": "Household
  currently caught up on rent payments". Universe: adults 18 and older in renter-occupied housing units. Value: No /
  (Yes + No); "occupied without rent" and non-responses are left out. Chosen because behind on rent is the earliest
  published step toward losing housing. It is housing insecurity, not a count of people without a home, and the map's
  words must say so. The 2025-2026 HTOPS releases dropped the rent and mortgage tables, so Cycle 09 is also the
  latest with this measure.
- Standard errors: the Census publishes a standard error for each **count**, not for the share. A share's standard
  error needs the covariance of the two counts, which the tables do not give, so `ci_low` and `ci_high` are null for
  Household Pulse. We do not guess an interval. The counts' standard errors are kept in bronze.
- `sample_size` is the state's Cycle 9 number of respondents (Table A1 of the state quality measures), the whole survey,
  not the number who answered this question. The tables carry the Census note: "These data are experimental. Users
  should take caution using estimates based on subpopulations of the data - sample sizes may be small and the standard
  errors may be large."
- Terms: Census Bureau statistical products are U.S. government works. The Census citation page read 2026-12-10
  (https://www.census.gov/about/policies/citation.html) says "Use the suggested citation if one is provided with the
  publication, data, code, or tool." None is provided with the tables, so `citation_text` follows the Census "Data
  Files" citation pattern (author, table name, product, vintage, URL, accessed on date).

## Rejected

Data centers and license-plate readers (national polls only, #2966), short-term rentals and traffic safety (nothing
comparable). A 2026 HTOPS cycle with a state figure for any topic does not exist.

### Access to health care: CDC PLACES, ZIP areas (#3117)

- Dataset: "PLACES: Local Data for Better Health, ZCTA Data, 2025 release", data.cdc.gov dataset `qnzd-25i4`
  (https://data.cdc.gov/d/qnzd-25i4). Rows last updated 2025-12-12. Fetched 2026-12-18 with the same filter as the
  counties: `https://data.cdc.gov/resource/qnzd-25i4.csv?measureid=ACCESS2&datavaluetypeid=CrdPrv&$limit=50000&$order=locationid`.
  29,983 ZIP areas, each with an estimate and its 95% interval.
- Same measure, same modelled-estimate caution, same licence as the county file. ZIP areas (ZCTAs) are the Census
  Bureau's approximations of ZIP codes, not the ZIP codes themselves.
- The rows carry no state. Each ZCTA takes the county that holds most of its homes in the HUD ZIP-county crosswalk
  (`bronze_jurisdictions_zip_county`; largest residential ratio, then total ratio). 36 ZCTAs the crosswalk doesn't
  list are not served, which leaves 29,947 in 2,952 counties.

## What serves it

- Bronze: `bronze.bronze_cdc_places_county` (`python -m ingestion.cdc.places`) and `bronze.bronze_census_pulse_state`
  (`python -m ingestion.census.household_pulse`). Each identifies as `open-navigator`, fetches each file once and keeps
  the source URL and fetch time; raw files are in `data/cache/surveys/<publisher>/<dataset>/` with a `source.json`.
- dbt: staging `stg_cdc_places_county`, `stg_census_pulse_state`; seed `survey_measure_seed` (curated metadata);
  marts `survey_measure` (PK `measure_id`) and `survey_area_estimate` (PK `measure_id, jurisdiction_id`; FK to
  `survey_measure` and `jurisdictions`), served in `public`. Areas match `jurisdictions` on `fips_code` (state 2 digits,
  county 5 digits). An area the source publishes with no jurisdiction, or with a suppressed estimate, has no row.
- ZIP areas (#3117): bronze `bronze.bronze_cdc_places_zcta` (`python -m ingestion.cdc.places --level zcta`), staging
  `stg_cdc_places_zcta`, mart `survey_zcta_estimate` (PK `measure_id, zcta`; FK to `survey_measure`; columns `zcta`,
  `county_fips`, `state_code`, `state`, `value_pct`, `ci_low`, `ci_high`), served in `public`. The API returns a
  county's ZIP areas as `zctas` when `county_fips=<5 digits>` is given and the measure is by county; the map's county
  drill-in that draws them is still to come.
- API: `GET /api/topics/{topic}/survey-map?state=&county_fips=` (`api/routes/topic_survey.py`) returns the topic's measure and its
  area estimates; a topic with no measure returns `measure: null` and no areas.

## What the reader sees

- **Compare menu.** Survey appears only on a topic with a measure. Homelessness adds it to its existing choices; health
  care and jobs, which have no for-or-against reading, get a two-choice menu, Meetings (the default) and Survey. An old
  `?compare=survey` link on a topic without a measure opens the default view.
- **One map, one measure.** `SurveyMap` replaces the meeting map while Survey is chosen, and the locations layer switch is
  hidden. An experience measure (CDC PLACES, Census Household Pulse) shades light to dark blue (`SURVEY_RAMP`); an
  opinion measure, which is the share opposed (state polls, #3444), shades light to dark in the site's own "spoke
  against" red (`SURVEY_OPPOSE_RAMP`, five tints of `BOX_COLORS.against`; owner, 2026-12-13, #3457). `surveyRampFor`
  picks the ramp, and the fill and the key both read it. An area with no estimate stays plain and the key says so.
- **Finest level, one scale.** A county measure draws every US county nationally and the state's counties on a drilled
  state; a state measure draws states, and a drilled state keeps its shade with "This survey isn't reported by county."
  The colour scale is always the whole country's range, so an area keeps its shade when the reader drills in.
- **Connecticut.** CDC PLACES reports Connecticut's 9 planning regions (091xx), which match `jurisdictions`, but the map's
  county shapes (us-atlas v3) are its 8 legacy counties (090xx). Planning regions don't nest in counties, so nothing is
  blended: Connecticut's counties stay plain and the hover says "Not available: Connecticut reports by planning region
  since 2022", as the census map does (#71).
- **Plain words.** The title names where the share is highest ("Starr County, Texas has the largest share of adults
  without health insurance: 43.5%"). The source line under the map says how old the data is ("data from Aug 20 to Sep
  16, 2024"). Publisher, definition, population, the modelled-estimate note and the citation sit behind the ⓘ.
- Survey values never enter the meeting shares or the divergence reading.
