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
foreign key. The result is AI text: the UI labels it an AI summary and shows nothing where a meeting has no row.

## The address rule

AGENTS.md (Privacy): we never tie a private person's home address to a record, and a title once read "Variances for
Property at 27 South 32nd". `stg_meeting_headline_ai` removes house-number street addresses from `title`, `summary` and
each decision `headline` before anything is served.

- Removed: a number, one to seven words, then a street suffix (Street, St, Avenue, Ave, Road, Rd, Drive, Dr, Lane, Ln,
  Boulevard, Blvd, Court, Ct, Way, Place, Pl, Circle, Cir, Parkway, Pkwy, Highway, Hwy, Terrace, Trail), plus a dangling
  preposition before it ("at", "on", "for", "near"...). "a dock project at 17 Constitution Road" becomes "a dock project".
- Kept: named places with no house number ("Main Street", "Route 52", "City Hall"). A number followed by "acres", "miles",
  "units" and the like is not an address.
- The rule over-strips on purpose ("3 items for Maple Street" loses the "3 items for"): privacy wins over fidelity.

The pattern lives in `dbt_project/macros/strip_street_address.sql` (`street_address_pattern()` and
`strip_street_address()`). Tests: `assert_strip_street_address_rule` (known cases) and
`assert_meeting_headline_no_street_address` (nothing served matches the pattern). Future runs also get a prompt rule
against writing addresses (a new prompt version); the SQL rule stays as the backstop.
