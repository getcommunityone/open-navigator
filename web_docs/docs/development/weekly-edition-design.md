---
title: Weekly edition for every place
description: Design for Our Town Weekly, a weekly edition for every place, built only from our own records, the base for the weekly email and for partner embeds.
---

# Weekly edition for every place

**Name (owner, 2026-12-16, #4213):** readers see **Our Town Weekly**, with the place at the end: "Our Town Weekly · Tuscaloosa,
Alabama". Inside a sentence it is "Our Town Weekly for Tuscaloosa, Alabama". The addresses stay `/this-week/…`. The words live
in `web_app/src/utils/newsletter.ts` and `packages/core-lib/src/core_lib/notify/newsletter.py`. "Weekly edition" and "place
paper" are names for the parts in the code and on this page, not words readers see. A nickname line under the title is #4212.

**Issue:** [#3476](https://github.com/getcommunityone/open-navigator/issues/3476) (Jira story CIV-6.2)
**Status:** approved (owner delegated review, 2026-12-13).
**Depends on:** [#3472](https://github.com/getcommunityone/open-navigator/issues/3472) (decisions take their government from the meeting).

## Problem

Residents can't see, week by week, what their local governments did. We have nothing to email them and nothing a
partner nonprofit can put on its own site. The owner asked for three things (2026-12-13):

1. alerts, with a weekly summary that is on by default;
2. a weekly "newspaper" for each place;
3. a way for other nonprofits to build on the platform or embed it.

These are three projects, built in this order, each with its own design and issues:

| # | Project | Builds on |
|---|---|---|
| 1 | **Weekly edition** (this page): a public "Our Town Weekly · [place]" page for every government, every week, with an archive | our meeting, decision and agenda records |
| 2 | **Sign-up, email and alerts** ([design](weekly-email-and-alerts-design.md)): residents sign up for their place; the weekly edition email is on by default; alerts for followed topics and places; one-click unsubscribe | project 1, Jira story CIV-6.2 |
| 3 | **Embed and build on**: an embed snippet for the edition, maps and topic feeds; partner API keys with clear limits | projects 1 and 2 |

## Decisions (owner, 2026-12-13)

- **Product:** CommunityOne Navigator, not Agile Navigator.
- **Reader:** residents. Nonprofits embed the same content.
- **Form:** a public web edition per place per week, with a permanent link and an archive. The same edition is the
  body of the weekly email and the thing partners embed.
- **Writing:** the first release is assembled from records only, with no AI-written text. A short AI-written top
  story may come later, only for places with enough recorded meetings that week, checked against the records and
  labelled as AI-written. It gets its own design.
- **Places:** every government with recorded meetings gets its own edition: city, town or township, school district
  and county. Lower-level detail matters most: a town or school district keeps its own edition and is never folded
  into its county. A county also gets a roll-up edition on top.
- **Quiet weeks:** a place with no recorded meetings that week still gets a short edition.
  **Decision, 2026-12-14 ([#3518](https://github.com/getcommunityone/open-navigator/issues/3518)):** only from the
  launch week on, the week of 7 December 2026 (dbt var `weekly_edition_launch_week`). Before it, only weeks with at
  least one recorded meeting get an edition; county roll-ups follow the same rule, counting their places' meetings. A
  quiet week of history is an empty page nobody was sent, and on the local build it was 73.6% of all editions.

## What an edition contains

**Header:** "Our Town Weekly · Sherborn, Massachusetts", with "7–13 December 2026" under it, the number of meetings recorded and
decisions found, and how many meetings are still being analysed ("2 meetings are still being analysed").

**Sections, in this order:**

1. **Decisions made.** Up to 10, most noteworthy first by the existing `item_interestingness` score. Each shows the
   title and summary from the analysis, the outcome and vote where we have them, and the body that decided. It
   links to the meeting at the moment the decision was discussed, where we have the timestamp.
2. **Meetings held.** Every meeting recorded that week: body, date, recording link and number of decisions.
3. **What came up.** *(Launch, #3555: plain counts only, no passage.)* The 10 most-discussed topics that week (most meetings first, ties by topic name; #3518,
   2026-12-14), with the full number on the edition ("The 10 most-discussed of 23 topics that came up"), as plain counts ("Housing came up in 2 meetings"). Words such as
   "rising" or "more than usual" appear only under the trends rule (`CLAUDE.md`, "Trends Are Shares"): at least 20
   recorded meetings in the period and place and 3 on the topic, compared as a share of meetings, never as raw counts.
4. **Coming up next week.** Agenda items, hearings and deadlines from `topic_upcoming`, with the agenda link. Each line shows the posted start time and room when the agenda has them (`start_time`, `location`); a missing time reads "Time not posted".

**On the page** (release review v1.0.0-rc.1, 2026-12-18, building on #4441):

- An empty "What came up" is left out; the counts line under the week already says what was recorded.
- "Coming up" is titled with the days it covers, counted from the reader's own day: read on 18 December, the week of
  14 to 20 December is "Coming up 18–20 December 2026". Lines dated before that day are left out. Once the whole week
  has passed the title is plain "Coming up".
- When every line has passed, the section is replaced by one link, "See the next meetings in [town]", to the town's
  Meetings tab, which lists the meetings ahead. An edition that never had lines still says "No agenda posted yet."

**Broadsheet newspaper layout (2026-12-24):** `/this-week/:jurisdictionId` (`web_app/src/pages/ThisWeek.tsx` +
`ThisWeek.css`) renders as a two-column small-town weekly newspaper (double-rule serif masthead, warm newsprint paper
container, single column on phone):

- **Main column (2/3):** Decisions made (first decision featured as Lead Decision, rest in a 2-column grid; when
  `decision_count` is 0 while meetings carry recorded decision counts, the empty message notes that no scored decisions
  are listed separately yet), Meetings held (2-column Public Record docket), What came up (plain-count digest, hidden
  when empty), and Analysed since last week (Late to Press).
- **Right rail (1/3):** Coming up (same `#4441` date filtering and empty state), plus live town desks pulled from
  existing site APIs when available and omitted when empty — `[Town] in the News` (`usePlaceNews`), Community Calendar
  (`usePlaceEvents`), Public Safety Briefs (`usePlacePublicSafetyNews`), and an `Inside [Town]` section index linking
  to the town's tabs.
- **Footer:** Home-delivery subscription box, 3-column Back Issues archive, and `NEUTRAL_LINE` in plain view.
- The HTML weekly email (`packages/core-lib/src/core_lib/notify/weekly_render.py`) uses the matching double-rule serif
  masthead, newsprint card styling, and section kickers (`Front Page`, `Public Record`, `Ahead`) while keeping its
  served-fields-only and CAN-SPAM rules unchanged.

**County roll-up:** the same sections. Every line names the government it came from ("Northport City Council"), and
lines are grouped by government within each section.

**Quiet week:** "No meetings were recorded in Sherborn this week", then section 4 and a link to the last edition
that had meetings. Quiet editions exist from the launch week (7 December 2026) on; earlier weeks with no recorded
meeting have no edition, so previous and next links skip them and name the week they go to (#3518, 2026-12-14).

**Late analysis:** a published edition never changes. A meeting analysed after its week's edition was published
appears in the next edition under "Analysed since last week", so links and emails stay stable.

## Rules

- **Only what is in a record.** Every title and summary is copied from an existing analysis or source record, and
  every line links to that record (`CLAUDE.md`, "No Fabricated Data").
- **Gaps are stated.** Missing data is shown as missing ("no agenda posted yet"), never filled in.
- **The label matches the scope.** The page title names the place and the week (`web_app/CLAUDE.md`).
- **Transformations in dbt.** Editions are dbt models with explicit primary and foreign keys.

## Data

### Prerequisites

1. **Decisions keep their government** ([#3472](https://github.com/getcommunityone/open-navigator/issues/3472)).
   On the local database, 62% of decisions have no `jurisdiction_id` because it is matched by name. The meeting's
   video already names the government for 92% of them. Without this fix, most decisions never reach an edition.
2. **Places linked to their counties.** `jurisdictions.county_name` is filled only for counties, and there is no
   place-to-county crosswalk. Towns and townships (county subdivisions) already carry the county in their census
   code: North Reading's `2501748955` contains Middlesex County, `25017`. Cities and school districts need the
   Census relationship files (place to county, school district to county), loaded once by a package loader and
   shaped in dbt. A place in two counties appears in both counties' roll-ups.

### Models

**Decision, 2026-12-13 ([#3511](https://github.com/getcommunityone/open-navigator/issues/3511)): no Census
relationship files.** The existing `jurisdiction_county_crosswalk` covers cities only (32,310 of 32,333 locally), one
county each, and no towns or school districts, so it isn't enough on its own. The warehouse already holds what closes
most of the gap: `stg_census_boundary` (Census 1:500k place, county subdivision and county polygons) and the county
code inside each town's geoid. `place_county` is built in dbt from those:

| Place | How its county is found | `relationship_source` | Local coverage |
|---|---|---|---|
| Town or township | first 5 digits of its 10-digit geoid | `cousub_code` | 36,421 of 36,421 |
| City | place polygon over county polygons; every county with at least 1% of the area, and always the largest | `place_boundary_overlay` | 32,312 (1,167 in two or more counties) |
| City with no polygon | `jurisdiction_county_crosswalk` | `county_fips_enrichment` | 21 |
| School district | every county the NCES school district to county file gives it (#3513) | `nces_relationship_file` | 13,192 of 13,628 districts, 4,019 of them in more than one county (GRF23 file, 19,311 district-county rows, local warehouse 2026-12-18) |
| School district the NCES file lacks | the county holding the district's point | `district_point` | 17 (10,856 of 10,893 before #3513) |
| School district with neither (special services districts, county offices of education) | the county where most of its schools are, from the NCES public school file (#6006) | `nces_school_file` | 392 of the 419 left (local, 2027-01-01). For districts the NCES district file has, this rule gives one of its counties for 13,019 of 13,033 |

`land_share` is the overlap share for cities, 1 for towns, and null where we have no area. What remains missing: a
school district that crosses a county line shows in one county's roll-up only, because the warehouse has no school
district boundaries. Closing that needs the NCES school district to county relationship file
([#3513](https://github.com/getcommunityone/open-navigator/issues/3513)).

**The NCES loader (#3513, first slice, 2026-12-16).** `python -m ingestion.nces.school_district_county --file <path>`
(`packages/ingestion/src/ingestion/nces/school_district_county.py`) loads the NCES EDGE school district to county
relationship file, already downloaded under `data/cache/nces/relationship/`, into
`bronze.bronze_nces_school_district_county`: one row per (`district_geoid`, `county_geoid`), PK both, with
`land_area_m2`, `district_land_area_m2` (the sum of the district's parts), `vintage_year` (raw text) and `source_url`.
It reads `.xlsx`, `.csv` and pipe- or tab-delimited text, matches headers by name, and stops with an error naming the
columns found when the district id or county column is missing. `LANDAREA` is published in square miles and stored as
square metres. The 2023 file (`GRF23.zip`, loaded 2026-12-16) has 19,311 pairs for 13,368 districts; 4,051 districts cross
a county line. `--dry-run` reports how many districts cross a county
line without writing. Still to do: download the file and run the loader (local machine), the staging model, the
`nces_relationship_file` source in `place_county` (keeping `district_point` only for districts the file lacks), the
dbt test that every school district with recorded meetings has a county, and the new coverage in the table above.

**`place_county` reads the NCES file (#3513, second slice, 2026-12-16; held for the owner's dbt rebuild).**
`stg_nces__school_district_county` shapes the bronze table: one row per (`district_geoid`, `county_geoid`),
`land_share` = the district's land in that county / all its land, `vintage_year` as an integer. A part with no land
(water only) is dropped unless it is the district's only part. `place_county` links each school district to every
county the file gives it (`nces_relationship_file`, with `land_share`). `district_point` is kept only for districts
the file lacks. The test `assert_place_county_school_district_with_meetings_has_county` lists school districts with
recorded meetings (`recorded_meeting_year`) and no county. It warns on any and fails past 37, the gap before the
file, so coverage can only get better. Still to do: load the file locally, rebuild `place_county` and its three
downstream edition models, fill in the coverage row above, and lower the test's bound.


**`place_county`**: one row per (jurisdiction_id, county_jurisdiction_id). PK on both columns; both are FKs to
`jurisdictions`. Columns: `relationship_source` (`cousub_code`, `place_boundary_overlay`, `county_fips_enrichment`,
`nces_relationship_file`, `district_point` or `nces_school_file`) and
`land_share` (the share of the place's land in that county, where the file gives it).

**`weekly_edition`**: one row per place per week.

| Column | Type | Notes |
|---|---|---|
| `jurisdiction_id` | text | PK part; FK to `jurisdictions` |
| `week_start` | date | PK part; the Monday of the week (weeks run Monday to Sunday) |
| `edition_kind` | text | `place` or `county_rollup` (CHECK) |
| `display_name` | text | e.g. "Sherborn, Massachusetts" |
| `meeting_count` | integer | meetings recorded that week |
| `decision_count` | integer | decisions found that week |
| `pending_analysis_count` | integer | meetings recorded but not yet analysed |
| `upcoming_count` | integer | items in "Coming up next week" |
| `topic_count` | integer | topics that came up that week, all of them (one per government and topic); the edition lists the 10 most-discussed (#3518) |
| `is_quiet` | boolean | no meetings recorded that week |
| `published_at` | timestamptz | when the Monday job published it |

A place gets editions from the week of its first recorded meeting onwards, every week after, quiet or not.
*Changed 2026-12-14 (#3518):* before the launch week (`weekly_edition_launch_week`, default 2026-12-07) only weeks
with a recorded meeting get an edition; from the launch week on, every week does.

**`weekly_edition_item`**: one row per line in an edition.

| Column | Type | Notes |
|---|---|---|
| `weekly_edition_item_id` | text | PK: md5 of edition key, section and source id |
| `jurisdiction_id`, `week_start` | text, date | FK to `weekly_edition` |
| `section` | text | `decisions`, `meetings`, `topics`, `next_week` or `analysed_since` (CHECK) |
| `rank_in_section` | integer | display order |
| `from_jurisdiction_id` | text | FK to `jurisdictions`: the government the line is about (differs from the edition's place in a county roll-up) |
| `title` | text | copied from the source record; the API filters private names and home addresses when it serves it (#5551) |
| `summary` | text | copied from the source record; null when the record has none |
| `source_kind` | text | `decision`, `meeting`, `topic` or `upcoming` (CHECK) |
| `source_id` | text | the source record's key |
| `source_url` | text | the meeting, recording or agenda link; required |
| `start_seconds` | integer | moment in the recording, when known |
| `start_time` | text | upcoming lines: the posted start time; null on every other line, and when the agenda posted none |
| `location` | text | upcoming lines: the posted room or place; null on every other line, and when the agenda posted none |

**Sources:** meetings from `recent_transcribed_meeting` and `meeting_browse`; decisions from
`item_interestingness` (with `event_decision`); topics from the meeting topic links; next week from `topic_upcoming`.
Before building, each source is checked for a usable date (for example, `meeting_browse.meeting_date` is stored as
text).

**As built (#3511, 2026-12-13).**

- *Meetings* are the recorded meetings `recorded_meeting_year` counts (`int_recorded_meeting`, one per
  `meeting_source_map.meeting_key`, dated by its `meeting_date`, a real date), not only the two serving tables above:
  `meeting_browse` holds only analysed meetings that pass its publishable-analysis gate and
  `recent_transcribed_meeting` only the last 180 days. Whether a meeting is analysed, its body and its decision count
  come from `event_meeting` and `item_interestingness` (922 of 12,532 scored decisions belong to meetings
  `meeting_browse` leaves out); `recent_transcribed_meeting` gives a title. `meeting_browse.meeting_date` (text) is not
  used.
  Meeting dates before 2 January 2006 are treated as wrong source dates (5 locally).
- *Decisions* are dated by `item_interestingness.occurred_at` (a date). They carry no moment in the recording yet, so
  `start_seconds` is null on decision lines.
- *Topics* come from `topic_transcript_link` (per recording), one line per government, week and topic, with the
  passage and moment of the link with the most keyword hits.
- *Next week* comes from `topic_upcoming.item_date` (a date). `topic_upcoming` keeps only what is still ahead, so only
  editions published from now on carry next-week lines; the backfilled weeks say "No agenda posted yet".
- *Item columns added* so a published line keeps everything its section shows: `occurred_on`, `body_name`, `outcome`,
  `votes_yes`, `votes_no` (decisions), `decision_count` (meetings; null while still being analysed) and
  `meeting_count` (topics). A record with no link is counted in the edition but gets no line.
- The model inputs are `int_weekly_edition__meeting`, `__meeting_copy`, `__source`, `__member` and `__spine`.

**As built (#3518, 2026-12-14).** `int_weekly_edition__spine` applies the launch-week rule: an edition's meeting weeks
(its own, or for a roll-up any member's) before the launch week, then every week from the launch week (or its first
meeting, if later) to the last full week. `weekly_edition.topic_count` counts every topic row of the edition's members
that week; `weekly_edition_item` keeps the 10 most-discussed topic lines per edition (var `edition_topic_limit`),
ordered by `meeting_count` desc, then topic name, then government, then `source_id`. A roll-up keeps 10 across all its
governments, not 10 each, and still groups them by government. Local build, as of 2026-12-14 (last full week 7 December):

| | Before (every week) | After (#3518) |
|---|---:|---:|
| Editions | 1,263,790 | 337,115 |
| Quiet share | 73.6% | 0.8% (2,782, all in the launch week) |
| Topic lines | 2,620,632 | 1,981,769 (638,863 removed by the cap) |
| Earliest week | 2006-04-10 | 2006-04-10 |

### Publishing

Editions are stored, not recomputed. A GitHub Actions workflow, copied from `.github/workflows/contact-retention.yml`,
runs every Monday at 6 a.m. Central. It builds the editions for the week that just ended and publishes them to the
public serving tables. It has a dry-run input. Once published, an edition's rows are not rewritten.

**As built (#3511, 2026-12-13).** `weekly_edition` and `weekly_edition_item` are dbt incremental models with
`incremental_strategy='append'` and `full_refresh=false`: a run appends only the editions for weeks not yet stored, and
even a full-refresh run leaves stored editions alone. A table rather than a snapshot, because a snapshot versions rows
that change, and an edition never changes; there are only new weeks to add. Lines are written for the editions
published since the newest edition that already has lines. A meeting or decision that reaches the warehouse after its
week was published goes into the next new edition's `analysed_since` section (a meeting that no published line shows,
or a decision whose meeting was shown as still being analysed), within 8 weeks (`edition_late_window_weeks`), so a newly
loaded archive doesn't flood one edition. The first build publishes every past week from the data as it stands. The
workflow is `.github/workflows/weekly-edition.yml`: by hand only (`workflow_dispatch`, dry run by default, which only
previews with `dbt show`); the Monday schedule is added once the owner approves writing to production.

**Decision, 2026-12-14 ([#3518](https://github.com/getcommunityone/open-navigator/issues/3518)), before the first
production run.** The first build publishes, from the data as it stands, every week with a recorded meeting back to
each place's first one, and every week from the launch week (7 December 2026, `weekly_edition_launch_week`) on, quiet
or not. Each edition lists at most 10 topics and keeps the full count in `topic_count`. Editions stay append-only. A
meeting loaded late for a week before the launch week that had no edition adds that week's edition on the next run;
late records for published weeks still land in the newest edition's `analysed_since`. Because the models are
`full_refresh=false`, applying the rule to a database that already holds editions needs the two tables removed by hand
first (the local database; production has none yet).

## API

- `GET /api/editions?jurisdiction_id=<id>` lists a place's editions, newest first, with week and counts.
- `GET /api/editions/{jurisdiction_id}/{week_start}` returns one edition: header fields and its lines grouped by
  section. `week_start` is serialized as an ISO date string.
- A place with no editions returns `200` with an empty list and a `reason` of "no editions yet for this place". An
  unknown week returns `404`. Nothing is made up to fill either case.
- `GET /api/editions/sample` names one real, published edition (its place and its week) for a reader who hasn't chosen
  a place ([#5489](https://github.com/getcommunityone/open-navigator/issues/5489)). Home's **See a sample** link opens
  that edition's own page. The pick is a fixed rule, not a recommendation: among city and town editions of the four
  newest weeks that recorded a meeting, the one with the most decisions; a tie goes to the newer week, then the most
  meetings, then the place id. A school district's or a county's edition is never the sample: the link sits beside
  "Get your town's weekly email". It serves no counts: the edition's own page counts late meetings too, and the two must not
  differ. With no edition at all it returns `200` with null fields and a `reason` of "no editions yet".

Projects 2 and 3 read these same routes.

As built (#3514, 2026-12-13): the routes are in `api/routes/editions.py`, tested by `tests/test_api_editions.py`. The
list also takes `?state=&city=` (the header picker's saved place) and resolves it to the one government with editions,
preferring city, then town, then school district, then county; no match answers `200` with an empty list and the
reason "no place matches this state and city". A quiet week's edition also names `last_meeting_week_start`, the most
recent earlier week with a meeting.

### This week so far (#4584, owner 2026-12-18)

The owner: "newsletters go out weekly but the website should be current". An edition is published only after its week
ends, so on its own the town page always led with last week. The website now also shows the week in progress:

- `weekly_edition_live_item` (dbt mart, `table`, rebuilt every run) holds the lines of the week after the last
  published one, normally this week, for every place with editions. It uses the same records
  (`int_weekly_edition__source`) and rules as `weekly_edition_item`: decisions (up to 10 per government), meetings, the
  10 most-discussed topics and next week's agenda items. It has no `analysed_since` section. Grain: one row per
  (jurisdiction_id, week_start, section, source_id); PK `weekly_edition_live_item_id`; `built_at` says when.
- `GET /api/editions?include_live=true` lists that week first, with `is_live: true`. Its counts are of the lines listed,
  and `published_at` is when the table was built. Without the parameter the list is unchanged, so the weekly email
  (Project 2) still reads only published editions: the newsletter stays weekly and never changes after it's sent.
- `GET /api/editions/{id}/{week_start}` answers the live week from the live table when no published edition exists.
- The town page and the home page's Your town ask for it. Top stories leads with this week when it has a meeting,
  reading "this week so far"; a place with nothing yet this week leads with last week, as before.

How current "so far" is depends on the nightly rebuild (#4582), which must run for the live week to move.

## Pages

- `/this-week/<jurisdiction_id>` shows the latest edition.
- `/this-week/<jurisdiction_id>/<week_start>` shows a given week, with previous and next links and the archive.
- `/this-week/<jurisdiction_id>/archive` lists every past week, newest first (#4130), under its year and then its month (#4412).
- The place page and the header's place picker link to "This week".
- The account menu, signed in or out, links to "Past newsletters" (the archive of the reader's place) and to
  "Newsletter and alerts" (Settings → Following, where the weekly email and topic alerts are switched on or off; signed
  out, that page offers the sign-in buttons and returns the reader to it) (#4130, owner, December 16, 2026).

As built (#3514, 2026-12-13): `web_app/src/pages/ThisWeek.tsx` (tests in `ThisWeek.test.tsx`), data calls in
`web_app/src/api/editions.ts`. `/this-week?state=&city=` resolves the header's place and redirects to
`/this-week/<jurisdiction_id>`. The edition is the Our Town Weekly tab of the place's pages ([Your town pages](./your-town-pages.md)); the picker
link is built by `thisWeekHref` in `web_app/src/utils/headerPlace.ts`. Picking another town in the header on
`/this-week/<jurisdiction_id>`, `/this-week/<jurisdiction_id>/<week_start>` or `/this-week/<jurisdiction_id>/archive`
routes through `/your-town?state=&city=&tab=weekly` (`townPickPath` in `web_app/src/utils/townPaths.ts`, #4619), which
redirects to the picked town's latest edition (`/this-week/<new_id>`) so the edition and the header both move to the new
town. A county roll-up groups its lines under each government's name.

### Place paper (launch, #3555, 2026-12-14)

Replaced on 2026-12-16 (#4204): the town's front page, `/jurisdiction/:jurisdictionId`, now leads with the same edition as
top stories and Coming up, and no page shows `PlacePaper.tsx`. See [Your town pages](./your-town-pages.md). Coming up on
that front page and on home's Your town block reads `GET /api/places/{id}/upcoming-meetings`. While that load is still
running, the page shows a skeleton for the meetings coming up and does not say the town has no meetings. If the load
fails, it shows that the meetings coming up could not be loaded, with Try again (#4620). The box as it was:

The owner asked for "a super simple place summary in local newspaper format on launch", under each place. The place
page (`/jurisdiction/:jurisdictionId/meetings`, `MeetingDocuments.tsx`) opens with a small box,
`web_app/src/components/PlacePaper.tsx` (tests in `PlacePaper.test.tsx`), built from the same two routes:

| Part | What it shows |
|---|---|
| Masthead | "[Place] · week of [dates]", for the latest edition with recorded meetings (the newest edition that isn't quiet); for example "Tuscaloosa, Alabama · week of 7–13 December 2026" |
| Headline | the top decision's title, as its own page shows it (private names shortened, home addresses removed, #5551); with no decision, the plain count ("4 meetings recorded") |
| Decisions made | up to 3 decision titles, each linked to its meeting |
| Meetings held | up to 3 meeting titles with their dates, each linked to the recording |
| Coming up | up to 3 agenda titles with their dates, from the newest edition's next week (that is, this week), only items not yet past; each linked to the agenda |
| Link | "Read the full edition" to `/this-week/<jurisdiction_id>/<week_start>` |

- A section with no lines is left out. A place with no week of meetings shows only "No meetings recorded for [Place]
  yet.": no numbers, no stand-in lines.
- No summaries, topics or transcript passages on the paper, and no trend words.
- A county roll-up starts each line with the government it came from ("Northport: City Council").
- The place page shows the place's name, never its raw id: the meeting-documents name, else the editions list's
  `display_name`. The old "This week in this place" link is replaced by the paper's "Read the full edition".

The Places list links a place by its census geoid (`/jurisdiction/0177256/meetings`). Both edition routes now take a
`jurisdiction_id` or a geoid and answer the canonical `jurisdiction_id`. A geoid can name two governments (a city's
place code can equal a school district's NCES id: `0404720` is Avondale and Maricopa Unified), so the government with
editions wins, then a city, a town, a county, a school district, the most populous on a tie. The list also answers
`display_name` for a place with no editions.

**Launch cleanup in the data (#3555).** `int_weekly_edition__source` now:

- serves no topic `summary` and no upcoming `summary` or `body_name`. Transcript passages were garbled caption text and
  named residents in full (AGENTS.md, Privacy and data ethics), and an upcoming row's passage for a scheduled meeting
  was an earlier meeting's transcript. A test on `weekly_edition_item.summary` keeps them null; only decision lines
  carry a summary. The full edition's "What came up" stays as plain counts;
- keeps one upcoming row per government, date and agenda link (scheme, `www.` and case ignored), then one per
  government, date and title, preferring the agenda row (on the local data, 1,241 items remain of 2,080 government and item pairs in `topic_upcoming`);
- keeps only upcoming items with their own title: not a title that is only the body name (`council`, `planning`),
  which `topic_upcoming` falls back to, and not organization events (`match_basis = 'hosted_by_org'`), which aren't the
  government's agenda. A Granicus column header leaked into the title ("Name, City Council", "Meeting Name, ...") is
  removed. `topic_upcoming`'s recurring calendar reaches 2030, but an edition only takes the week after its own.

The edition models are `full_refresh=false`, so the cleanup reaches stored editions only after the two tables are
dropped by hand and rebuilt (the local database; production has none yet).

## Serving on Neon (#3515)

`publish_public_serving` serves both tables. In the default `view` mode that costs nothing: the views read gold. In
`materialize` mode (the self-contained public layer sized for Neon, whose budget is under 500 MB for everything) the
tables are copied, and the whole archive would not fit. Measured on the local build (2026-12-13):

| Relation | Every week back to 2006 | Last 52 weeks |
|---|---:|---:|
| `weekly_edition` | 1,263,790 editions (about 141 MB) | not measured yet |
| `weekly_edition_item` | 3,270,324 lines (about 1.4 GB) | 682,070 lines |

So materialize mode keeps a window: only editions whose `week_start` is within the last 52 weeks, and only their
lines (decision, cloud worker 1, 2026-12-15: a bounded window rather than slimming topic passages, because it keeps
every served edition whole). The var `weekly_edition_serving_weeks` (default 52) changes it. Both tables use the same
cut-off, so every served line keeps its edition, and the previous and next links, which the API computes from the
served table, stay inside the window. The full archive stays in gold.

The API needs no change for this: `GET /api/editions` lists only what `public.weekly_edition` holds, and an edition
outside the window answers 404 "No edition for this place and week", as an unknown week always has; never a 500. The
standalone tables get their own primary-key indexes and a `(jurisdiction_id, week_start, section, rank_in_section)`
index for the edition page.

Still to measure on a materialize-mode publish: the window's size in MB for both tables, recorded here and on #3515.

## Tests

- **dbt:** keys and relationships on all three models; `section`, `edition_kind` and `source_kind` values; every
  item has a `source_url`; a county roll-up contains its towns' and cities' lines; a quiet week produces an edition
  with `is_quiet` true and no meeting lines.
- **API:** both routes for a full week, a quiet week, a county roll-up, a place with no editions and an unknown week.
- **Pages:** a full week, a quiet week, a county roll-up showing each line's government, and the empty state.

## Order of work

Each step is its own issue and pull request.

1. [#3472](https://github.com/getcommunityone/open-navigator/issues/3472): decisions take their government from the meeting.
2. `place_county`: load the Census relationship files and link places to counties.
3. `weekly_edition` and `weekly_edition_item`, and the Monday workflow.
4. The API routes and the pages.

## Not in this design

- The weekly email, sign-up, unsubscribe and alerts (project 2).
- Embeds and partner API keys (project 3). Today `.huggingface/nginx.conf` sends `X-Frame-Options: SAMEORIGIN`, and
  the CORS allowlist in `api/origins.py` also validates OAuth redirects, so embedding needs its own design.
- AI-written top stories.
- A printable PDF edition.
