---
title: Meeting headline serving and the address rule
sidebar_label: Meeting headlines
---

# Meeting headline serving and the address rule

Data layer for [#1846](https://github.com/getcommunityone/open-navigator/issues/1846). The headline tier
([#1832](https://github.com/getcommunityone/open-navigator/issues/1832)) writes a title, a short summary and up to 5
decisions per meeting to `bronze.bronze_meeting_headline_ai`, keyed by `(video_id, prompt_version)`.

## Serving

| Layer | Model | Grain |
| --- | --- | --- |
| staging view | `stg_meeting_headline_ai` | one row per `video_id`: the latest `prompt_version` by `created_at` |
| gold table, published as `public.meeting_headline` | `meeting_headline` | one row per `video_id` |

`public.meeting_headline` columns: `video_id` (primary key), `title`, `summary`, `decisions` (jsonb array of
`{headline, outcome}`), `prompt_version`, `model`, `created_at`. `video_id` relates to
`event_youtube_with_jurisdiction.video_id`. That model is a view, so the link is a dbt `relationships` test, not a database
foreign key. The result is AI text: the UI labels it "Summary" (owner, 2026-12-30, #5671: not "AI summary") and shows nothing where a meeting has no row.

**Where it shows.** A full analysis always wins. Where a meeting has none, its light summary fills in, labelled "Summary", on:
- meeting card lists (`MeetingCardList`);
- topic meeting lists (`TopicMeetingList`);
- the meeting page;
- since [#2095](https://github.com/getcommunityone/open-navigator/issues/2095), the home page's What's New rail and Recent meetings grid (`utils/whatsNewCard.ts`).

A meeting with neither still says "Not read yet" (#4566). New summaries reach the site only after `meeting_headline` is rebuilt. On 2026-12-06 the served table was 347 rows behind bronze (3,287 against 3,634).

## The address rule

AGENTS.md (Privacy): we never tie a private person's home address to a record, and a title once read "Variances for
Property at 27 South 32nd". **House numbers are removed; street names are kept.** `stg_meeting_headline_ai` applies
this to `title`, `summary` and each decision `headline` before anything is served.

- Removed: the number (and "block" / "block of") before a street name: one to seven words and a street suffix (Street,
  St, Avenue, Ave, Road, Rd, Drive, Dr, Lane, Ln, Boulevard, Blvd, Court, Ct, Way, Place, Pl, Circle, Cir, Parkway, Pkwy,
  Highway, Hwy, Terrace, Trail). A run of numbers ("812 - 224", "115 through 185") goes too. Prepositions stay:
  "on 21 East Main Street Improvements" becomes "on East Main Street Improvements"; "at 17 Constitution Road" becomes
  "at Constitution Road"; "700 Block Main Street" becomes "Main Street".
- Removed: a trailing "and 371", "& 371" or ", 371" (a second address cut off by the 12-word title limit; a year is never
  removed), and a suite, unit or apt number after a street.
- Kept: "Route 52", "Highway 158", "73.29 acres", "3 items", agenda labels such as "item 8A", and named places.
- Limit: a number is only found when a street suffix follows it. "605 East Main" with no suffix stays.

The rule lives in `dbt_project/macros/strip_street_address.sql`. Tests: `assert_strip_street_address_rule` (known
cases) and `assert_meeting_headline_no_street_address` (nothing served matches the house-number pattern). Future runs
also get a prompt rule against writing addresses (a new prompt version); the SQL rule stays as the backstop.
