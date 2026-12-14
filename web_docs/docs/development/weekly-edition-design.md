---
title: Weekly edition for every place
description: Design for a weekly "This week in [place]" edition built only from our own records, the base for the weekly email and for partner embeds.
---

# Weekly edition for every place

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
| 1 | **Weekly edition** (this page): a public "This week in [place]" page for every government, every week, with an archive | our meeting, decision and agenda records |
| 2 | **Sign-up, email and alerts**: residents sign up for their place; the weekly edition email is on by default; alerts for followed topics and places; one-click unsubscribe | project 1, Jira story CIV-6.2 |
| 3 | **Embed and build on**: an embed snippet for the edition, maps and topic feeds; partner API keys with clear limits | projects 1 and 2 |

## Decisions (owner, 2026-12-13)

- **Product:** Open Navigator, not Agile Navigator.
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

## What an edition contains

**Header:** "This week in Sherborn, Massachusetts · 7–13 December 2026", the number of meetings recorded and
decisions found, and how many meetings are still being analysed ("2 meetings are still being analysed").

**Sections, in this order:**

1. **Decisions made.** Up to 10, most noteworthy first by the existing `item_interestingness` score. Each shows the
   title and summary from the analysis, the outcome and vote where we have them, and the body that decided. It
   links to the meeting at the moment the decision was discussed, where we have the timestamp.
2. **Meetings held.** Every meeting recorded that week: body, date, recording link and number of decisions.
3. **What came up.** Topics discussed that week, as plain counts ("Housing came up in 2 meetings"). Words such as
   "rising" or "more than usual" appear only under the trends rule (`CLAUDE.md`, "Trends Are Shares"): at least 20
   recorded meetings in the period and place and 3 on the topic, compared as a share of meetings, never as raw counts.
4. **Coming up next week.** Agenda items, hearings and deadlines from `topic_upcoming`, with the agenda link.

**County roll-up:** the same sections. Every line names the government it came from ("Northport City Council"), and
lines are grouped by government within each section.

**Quiet week:** "No meetings were recorded in Sherborn this week", then section 4 and a link to the last edition
that had meetings.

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

**`place_county`**: one row per (jurisdiction_id, county_jurisdiction_id). PK on both columns; both are FKs to
`jurisdictions`. Columns: `relationship_source` (`cousub_code` or `census_relationship_file`) and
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
| `is_quiet` | boolean | no meetings recorded that week |
| `published_at` | timestamptz | when the Monday job published it |

A place gets editions from the week of its first recorded meeting onwards, every week after, quiet or not.

**`weekly_edition_item`**: one row per line in an edition.

| Column | Type | Notes |
|---|---|---|
| `weekly_edition_item_id` | text | PK: md5 of edition key, section and source id |
| `jurisdiction_id`, `week_start` | text, date | FK to `weekly_edition` |
| `section` | text | `decisions`, `meetings`, `topics`, `next_week` or `analysed_since` (CHECK) |
| `rank_in_section` | integer | display order |
| `from_jurisdiction_id` | text | FK to `jurisdictions`: the government the line is about (differs from the edition's place in a county roll-up) |
| `title` | text | copied from the source record |
| `summary` | text | copied from the source record; null when the record has none |
| `source_kind` | text | `decision`, `meeting`, `topic` or `upcoming` (CHECK) |
| `source_id` | text | the source record's key |
| `source_url` | text | the meeting, recording or agenda link; required |
| `start_seconds` | integer | moment in the recording, when known |

**Sources:** meetings from `recent_transcribed_meeting` and `meeting_browse`; decisions from
`item_interestingness` (with `event_decision`); topics from the meeting topic links; next week from `topic_upcoming`.
Before building, each source is checked for a usable date (for example, `meeting_browse.meeting_date` is stored as
text).

### Publishing

Editions are stored, not recomputed. A GitHub Actions workflow, copied from `.github/workflows/contact-retention.yml`,
runs every Monday at 6 a.m. Central. It builds the editions for the week that just ended and publishes them to the
public serving tables. It has a dry-run input. Once published, an edition's rows are not rewritten.

## API

- `GET /api/editions?jurisdiction_id=<id>` lists a place's editions, newest first, with week and counts.
- `GET /api/editions/{jurisdiction_id}/{week_start}` returns one edition: header fields and its lines grouped by
  section. `week_start` is serialized as an ISO date string.
- A place with no editions returns `200` with an empty list and a `reason` of "no editions yet for this place". An
  unknown week returns `404`. Nothing is made up to fill either case.

Projects 2 and 3 read these same routes.

## Pages

- `/this-week/<jurisdiction_id>` shows the latest edition.
- `/this-week/<jurisdiction_id>/<week_start>` shows a given week, with previous and next links and the archive.
- The place page and the header's place picker link to "This week".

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
