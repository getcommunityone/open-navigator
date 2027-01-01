---
sidebar_position: 49
title: Daily coverage report
description: The daily email on how complete our record is for cities, towns and counties, nationally and per state, with each measure, its source table and how to install the timer (#4445).
---

# Daily coverage report

Every morning at 07:30 Central the owner gets one email on how complete our record is: for cities, towns and counties,
nationally and for each state, with the change since the last snapshot. It also lists what the crawls added in the last
24 hours and any job that stalled or failed.

## How it works

1. The dbt model `coverage_daily` (`dbt_project/models/marts/coverage_daily.sql`) adds today's snapshot. All the SQL is
   in dbt. A second run on the same day replaces that day's rows; earlier days are never touched, so the change is a
   subtraction of two stored days. Never build it with a full refresh, which would drop the history.
2. `python -m core_lib.coverage_report` builds the snapshot, reads today's and the last earlier day's rows, and prints the
   email. With `--send` it mails it to the address in `COVERAGE_REPORT_TO` through the mail transport in
   `core_lib.email` (`EMAIL_TRANSPORT`, `SMTP_*`, `EMAIL_FROM`). No address is in the code.

| Option | What it does |
|---|---|
| (none) | Builds today's snapshot and prints the text of the email. |
| `--send` | Mails it to `COVERAGE_REPORT_TO` instead of printing it. |
| `--summary` | Prints the short form the owner reads: for each kind, a line per measure with the share of people, the number of governments, their share and the change. |
| `--date YYYY-MM-DD` | Reports on that stored day (it builds nothing for a day other than today); its history is the days before it. |
| `--no-build` | Reads the stored snapshot without building. |

## The table

`gold.coverage_daily`, one row per `report_date`, `state_code`, `jurisdiction_kind` and `measure` (the primary key).
`state_code` is `US` for the national row. `value` is an integer, and `NULL` when the source can't be read (the email
says "not available", never 0). `source` names the table the value came from.

The table is internal, so it lives in `gold` and is not published to `public` (the issue named `public.coverage_daily`;
`public` is for what the API serves, and nothing serves this).

## Every government is accounted for

The owner's rule (2026-12-17): we have about 90,000 governments, and every one is counted. The Census of Governments 2022
(`bronze_census_government_unit`, active units, `source_year` 2022) is the yardstick: 3,031 counties, 19,465 municipal
(our cities), 16,144 township (our towns and townships), 12,545 school districts and 39,313 special districts, 90,498 in all.
Its dependent school districts are not separate governments and are left out.

The kinds, from our list:

| Kind | From | Government when |
|---|---|---|
| `county` | `jurisdictions`, category `county` | `is_government` |
| `city` | `jurisdictions`, category `municipality` | `is_government` |
| `town` | `jurisdictions`, category `township` | `is_government` |
| `school_district` | `jurisdictions`, category `school_district` | `is_government` |
| `special_district` | `special_districts` | always (every row is a Census unit) |
| `state` | `jurisdictions`, category `state` | 52 rows, outside the Census count |

Every row of our two lists lands in exactly one bucket: **in our list** (`is_government`), or **not a government**
(`is_government` false: census-designated places, townships and subdivisions with no government, counties with no
government). Today: 90,342 governments + 34,575 other rows + 52 states = 124,969 = 85,656 `jurisdictions` + 39,313
`special_districts`.

| Measure | Counts |
|---|---|
| `census_governments` | Census 2022 active units of the kind (state from the unit, else from its state FIPS code) |
| `in_our_list` | governments of the kind in our list (the same figure as `governments`) |
| `matched_to_census` | Census units tied to one of our governments: county by state+county FIPS = `geoid`, city by state+place, town by state+county+subdivision, special district by `census_gov_id`. School districts are `NULL` (not available): our list holds no Census id or FIPS code for them |
| `not_governments` | our rows with `is_government` false, by kind (0 for special districts) |

The email shows "Ours − Census" as the plain gap between the two counts. It is a difference of counts, not a list of the
units that differ.

## The coverage measures

A **government** is as above. Each measure is the number of governments of that kind that have the thing.

| Measure | Counts governments with | Source |
|---|---|---|
| `governments` | all of them | `jurisdictions` (`is_government`), `special_districts` |
| `with_website` | a `website_url` | `jurisdictions.website_url`, `special_districts.website_url` |
| `with_meeting_page` | a meeting page on record | `jurisdiction_meeting_source` |
| `with_youtube_channel` | a YouTube channel that isn't flagged as junk | `bronze_events_channels` (the `jurisdictions` list of each channel) |
| `with_video` | a meeting video | `meeting_video_jurisdiction` |
| `with_transcript` | a meeting with a transcript | `meeting_source_map` (`is_recorded`) |
| `any_meeting_on_record` | any meeting: a recorded or Open Publica meeting, a portal meeting or a video | `meeting_source_map`, `platform_meeting`, `meeting_video_jurisdiction` |
| `meeting_last_30_days` | a meeting dated in the last 30 days | `meeting_source_map`, `platform_meeting` |
| `upcoming_meeting` | a meeting from today to a year ahead | `platform_meeting` |
| `with_officials` | a current official | `person_government` (`is_current`) |
| `with_local_events` | a local-events calendar | `city_event` (`on_calendar`) |

### Mayor, council, and how far the meetings have been read

The owner asked for these in each kind's section (2027-01-01, #6014). Each has a count and a `_pop` measure. A kind is
counted only when its source holds at least one government of that kind; otherwise the line says "not available".

| Measure | Counts governments with | Source |
|---|---|---|
| `with_mayor` | a current mayor (not a vice mayor or mayor pro tem). Cities and towns only: most counties and all school districts have no mayor, so those two sections have no mayor line | `person_government` by `is_mayor_title`, `body_membership` (role mayor) |
| `with_council_members` | a current member of its council or board: council members and aldermen, county commissioners and supervisors, select boards, school boards. Staff and other boards are left out | `person_government` by `holds_council_seat`, `body_membership` (main governing body) |
| `with_speaker_labels` | a meeting whose voices are told apart (speaker diarization), named or not | `meeting_reading_turn` (`speaker_label`), `bronze_openpublica_transcript` (diarization), `platform_meeting_speaker` |
| `with_topics` | a meeting tagged with one of our topics | `topic_meeting` |
| `with_decisions` | a decision or vote on record | `int_civic__decision_place`, `meeting_decision_item`, `openpublica_meeting_vote` |
| `with_policy_frames` | a speaker's reason on one of our topic questions sorted into a policy frame (money, fairness, safety and so on) | `meeting_reading_side_reason`, `topic_question_reason` (`policy_frame_id`) |

`with_council_members` can be larger than `with_current_members` (under Leaders and bodies): that one counts only people
already tied to a body in `body_membership`, which holds few counties and school boards.

### Documents, bodies and leaders

Each has a count and a `_pop` measure per kind, like the rest.

| Measure | Counts governments with | Source |
|---|---|---|
| `with_agenda` | an agenda on record | `event_meeting_document` (document_type agenda), `platform_meeting` (`agenda_url` or `has_agenda_text`) |
| `with_minutes` | minutes on record | `event_meeting_document` (minutes), `platform_meeting` (`minutes_url` or `has_minutes_text`) |
| `with_agenda_last_90_days` | an agenda dated in the last 90 days | the same, by `doc_date` and `meeting_date`, from 90 days ago to today (a future date is not counted) |
| `with_governing_body` | a governing body | `governing_body` |
| `with_current_members` | a current member of a body | `body_membership` (`is_current`) |
| `with_members_by_district` | a current member with a district | `body_membership` (`is_current`, `district` not empty) |
| `with_council_district_map` | a district map with a geometry | `council_district` (today only Tuscaloosa) |

Not used: `civic_eventdocument` (no government id) and `meeting_document` (24 rows, not a dbt model). `jurisdiction_document`
holds one comprehensive plan and no agendas or minutes.

For these seven measures a kind is counted only when its source holds at least one government of that kind, for every kind.
Otherwise the figure is "not available": that is why school-district members and every special-district figure are not
available, and county district maps too, rather than 0. The agenda store's documents were mostly read in 2026, so
"agenda in the last 90 days" is close to "agenda on record" for now.

**Leaders** (state `US`, kind `all`) count people, not governments, from `person_government`:

| Measure | Counts |
|---|---|
| `officials_local` | current local officials |
| `officials_linked_to_government` | of those, with a `jurisdiction_id` |
| `officials_not_linked_to_government` | of those, without one: the biggest gap |
| `officials_on_a_body` | with a current `body_membership` row for their `person_id` |
| `officials_with_district` | with a district |
| `officials_with_email` | with an email address (a count only; no address is shown) |
| `officials_with_photo` | with a photo |

What is left out: rows with office `committee` (the state legislature's committee memberships, about 33,700), office
`executive` (governors, secretaries of state and other state executives, 111) and anyone linked to a state. What is kept:
offices `government` (councils, mayors, boards), `school_board` and `county`. Former officials (`is_current` false) are
left out too.

**A source that can't carry a kind says so.** For school districts and special districts a measure is counted only when its
source holds at least one government of that kind. Otherwise we never looked, and the figure is `NULL` ("not available"),
never 0. Today that makes school-district officials and local events, and every special-district measure but
`governments` and `with_website`, not available. Special districts are a lower-priority section of the email.

Crawl totals (state `US`, kind `all`) count rows added in the last 24 hours at the moment of the run:

| Measure | Source |
|---|---|
| `youtube_videos_added_24h` | `bronze_event_youtube.loaded_at` |
| `platform_meetings_added_24h` | `bronze_platform_meeting.first_seen_at` |
| `openpublica_meetings_added_24h` | `bronze_openpublica_meeting.ingestion_date` |
| `meeting_pages_surveyed_24h` | `bronze_jurisdiction_meeting_source.surveyed_at` |

A measure whose source table has no rows is stored as `NULL` with source `not available`.

Limits to know when reading the numbers:

- Only the meeting portals (`platform_meeting`) list meetings ahead of today, so `upcoming_meeting` counts governments on
  a portal we read, not every government with a meeting coming.
- `with_officials` and `with_local_events` are small because few governments have been read for them yet, not because
  the rest have none.
- These are counts of governments, so they are about what we hold, never a claim about a place or a trend in the world.

## People, not only governments

Most of the 90,000 governments are tiny, and they overlap: a person lives in one county, often one city or town, one
school district and several special districts. So a count of governments overstates the gap, and the headline is the
**share of people**: the share of a kind's population that lives in a government with the thing ("53.7% of Americans live
in a county with a meeting page on record", against 39.3% of counties). The email gives that first, then the count of
governments with its share. It says under the tables: "A person lives in one county, often one city or town, and one
school district, so these rows overlap and are not added up." The layers are never added together.

For each coverage measure `m`, `coverage_daily` also holds `m_pop`: the summed `jurisdictions.population` of the kind's
governments that have it, and `governments_pop`, the kind's total (the denominator). The values are integers (the largest,
about 321 million, fits). The share is computed in the report, in Python.

- A government with no population (`NULL`) is left out of both the numerator and the denominator. It is never read as 0
  people.
- **Towns and townships** take their population from the Census Bureau's population estimates (#4468): the ACS table
  behind `jurisdictions.population` holds places, not county subdivisions. `python -m ingestion.census.load_subcounty_population`
  loads `sub-est2025.csv` (vintage 2025, July 1 2025 estimates) into `bronze.bronze_census_subcounty_population`, and
  `jurisdictions` uses it for a 10-digit (county subdivision) geoid with no ACS figure. Measured read-only on
  2026-12-18: 16,193 of the 16,203 township governments match (21,006 of 36,421 town rows, 104.6 million people).
  `jurisdictions` is `protected_after_drop`, so the figures appear after the owner's next build of it; until then
  town shares stay "not available".
- **Special districts have no population**, so their population measures are `NULL` too.
- 2,287 school districts have no population in `jurisdictions`; their shares cover the 9,919 that do.
- A kind whose total population is 0 or missing gives "not available", not a share.
- The share's change is shown in points since the prior stored day.

### Metro areas (#4468)

The owner asked for a fairer percent complete by metro area. The first step is in the warehouse: `gold.cbsa_county`, one
row per county in a metropolitan or micropolitan statistical area (CBSA), from the Census Bureau's current delineation
(July 2023, OMB Bulletin 23-01, Lists 1 and 2; public domain).

- **Load:** `python -m ingestion.census.load_cbsa_delineation` downloads the two files once to `data/cache/census/cbsa/`
  and upserts `bronze.bronze_census_cbsa_county` (1,915 counties) and `bronze.bronze_census_cbsa_principal_city`
  (1,294 principal cities). `--dry-run` reads and counts without writing.
- **Model:** `cbsa_county` (primary key `county_jurisdiction_id`; `cbsa_code`, `cbsa_title`, `cbsa_type` metropolitan or
  micropolitan, `is_central_county`, `principal_city_jurisdiction_id`, `state_code`, `state`, `delineation_year`). The
  principal city is the area's first one in the Census list, the first name in its title. On 2026-12-18 every county
  (1,915) and every area's first principal city (935) matched a jurisdiction: 393 metropolitan and 542 micropolitan
  areas. Counties outside every CBSA have no row.
- **Per area:** `gold.coverage_metro` (primary key `cbsa_code`, gold only) gives each of the 935 areas its counties,
  population (the sum of its counties' population, `NULL` when none is known), whether its first principal city and its
  central counties have a meeting page (`jurisdiction_meeting_source`) and a meeting video
  (`meeting_video_jurisdiction`), and `population_covered`: the people of its counties whose county has a meeting page.
- **In the daily table:** `coverage_daily` holds national rows (`state_code` 'US') under two kinds:
  - `metro` (metropolitan areas only): `metros`, `metros_principal_city_meeting_page`, `metros_principal_city_video`,
    `metros_central_county_meeting_page`, `metro_population`, and `metro_population_covered`, the people living in a
    metro area whose principal city has a meeting page.
  - `outside_metro` (county governments in no metropolitan area: micropolitan and rural counties): `counties`,
    `counties_meeting_page`, `population` and `population_covered`.
- **In the email:** a "Metro areas" section after the four kinds: the counts with their share of the 393 metro areas
  and their change, the people covered in metro areas and outside them, and the ten largest metro areas whose principal
  city has no meeting page, read from `coverage_metro`. On 2026-12-18: 238 of 393 (60.6%) principal cities have a
  meeting page, covering 197.0 of 288.3 million people in metro areas (68.3%); outside them, 648 of 1,946 counties,
  19.2 of 45.6 million people (42.2%). The report builds `coverage_metro` with `coverage_daily`.
- **Town population** comes from the Census population estimates (see "People, not only governments"): town shares
  appear after the owner's next build of `jurisdictions`.

## Two benchmarks for every figure

The coverage and crawl tables show, for each figure, today's value and two comparisons. Both are computed in the report
from the stored rows of `gold.coverage_daily`; there is no other table.

- **vs yesterday**: the change since the last stored day before the report's day (the day before when the timer ran,
  else the one earlier). "new" means that day had no figure.
- **vs average**: today minus the average of the previous 7 stored days, today not included. Only days that exist count,
  and a `NULL` is left out, never counted as 0. When fewer than 7 days exist the cell says how many ("avg of 3 days"), and
  with none it says "no history yet".

A crawl total is already a 24-hour change, so its average is the best benchmark. A crawl that added **less than half**
its average is a slowdown, and the email lists it first, in plain words: "YouTube meeting videos added: 1,204, well below
the 7-day average of 3,500". The accounted-for table and the per-state section show today's value and the change since
yesterday only, to stay short on a phone.

The email's order: slowdowns, accounted for, county, city, town and school district tables, special districts, crawl totals
and jobs, then each state.

## Jobs

Jobs that stalled or failed in the last 24 hours come from `core_lib.job_watch`: a running job its saved state marks
stalled, and a launched job (`data/cache/batch_jobs/launch_*.log`) whose `.exit` file holds an error code or is missing.
The email gives the job's name and code only, never a log line. It reads `data/cache` of the checkout it runs in, so run
it from the main checkout.

## Install the timer

```bash
cp packages/core-lib/systemd/coverage-report.* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now coverage-report.timer
```

`COVERAGE_REPORT_TO` and the `SMTP_*` settings must be in `.env` (the service reads it), with `EMAIL_TRANSPORT=smtp`;
the default `console` transport only logs.

| Do this | Command |
|---|---|
| Next run | `systemctl --user list-timers coverage-report.timer` |
| Run it now | `systemctl --user start coverage-report.service` |
| See the last run | `journalctl --user -u coverage-report.service -n 50` |
| Try it without sending | `python -m core_lib.coverage_report --no-build` |
| Stop it | `systemctl --user disable --now coverage-report.timer` |

The timer uses `Persistent=true`, so a laptop that was asleep at 07:30 sends the email when it wakes.
