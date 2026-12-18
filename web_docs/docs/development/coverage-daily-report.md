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
| `--date YYYY-MM-DD` | Reports on that stored day (it builds nothing for a day other than today). |
| `--no-build` | Reads the stored snapshot without building. |

## The table

`gold.coverage_daily`, one row per `report_date`, `state_code`, `jurisdiction_kind` and `measure` (the primary key).
`state_code` is `US` for the national row. `value` is an integer, and `NULL` when the source can't be read (the email
says "not available", never 0). `source` names the table the value came from.

The table is internal, so it lives in `gold` and is not published to `public` (the issue named `public.coverage_daily`;
`public` is for what the API serves, and nothing serves this).

A **government** is a row of `jurisdictions` with `is_government`. Its kind is `county`, `town` or `city` from
`jurisdiction_type`. That gives 19,474 cities, 16,203 towns and 3,146 counties; the 32,333 cities and 36,421 towns in
the issue counted places that are not governments. School districts and states are left out.

## The measures

Each government measure is the number of governments of that kind that have the thing.

| Measure | Counts governments with | Source |
|---|---|---|
| `governments` | all of them | `jurisdictions` (`is_government`) |
| `with_website` | a `website_url` | `jurisdictions.website_url` |
| `with_meeting_page` | a meeting page on record | `jurisdiction_meeting_source` |
| `with_youtube_channel` | a YouTube channel that isn't flagged as junk | `bronze_events_channels` (the `jurisdictions` list of each channel) |
| `with_video` | a meeting video | `meeting_video_jurisdiction` |
| `with_transcript` | a meeting with a transcript | `meeting_source_map` (`is_recorded`) |
| `any_meeting_on_record` | any meeting: a recorded or Open Publica meeting, a portal meeting or a video | `meeting_source_map`, `platform_meeting`, `meeting_video_jurisdiction` |
| `meeting_last_30_days` | a meeting dated in the last 30 days | `meeting_source_map`, `platform_meeting` |
| `upcoming_meeting` | a meeting from today to a year ahead | `platform_meeting` |
| `with_officials` | a current official | `person_government` (`is_current`) |
| `with_local_events` | a local-events calendar | `city_event` (`on_calendar`) |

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
