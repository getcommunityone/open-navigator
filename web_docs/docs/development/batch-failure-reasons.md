---
sidebar_position: 46
title: Why videos failed (Batch Job Status)
description: Click the red failed count on the Videos or Transcripts row to see the reasons behind it, grouped, with the videos for each (#792).
---

# Why videos failed

Issue [#792](https://github.com/getcommunityone/open-navigator/issues/792).

On **Admin → Batch Job Status**, the Videos and Transcripts rows show a red failed count. Click it to open
`/admin/batch-jobs/failures?stage=…&cohort=…&state=…`.

## What the page shows

- **A title that states the scope exactly:** the stage, the Filter (cohort), and the state or "All states". The same
  three values are in the URL, so a refresh or a shared link shows the same numbers.
- **Reason groups,** biggest first, each with its count, its share, and a short "what to do" line.
- **Raw error text** under each group, merged only where messages differ by a long number (an id, a byte count).
  Click one to list its videos (YouTube link, title, jurisdiction, state), 50 at a time.
- **An empty state** ("No failed videos recorded for this scope") when nothing failed. No placeholder numbers.

## Where the numbers come from

The count is the number of rows in `bronze.bronze_event_youtube` whose `transcript_file_error` is not NULL, with the
same cohort and state filters as the stage report. Videos and Transcripts show the same number because both count
those rows. The reason counts add up to that total.

| Group | Matches text such as | What to do |
|---|---|---|
| YouTube blocked the request (bot check) | "Sign in to confirm you're not a bot" | Refresh `youtube_cookies.txt`; check the VPN |
| Rate limited or over quota | "429", "Too Many Requests" | Wait, retry a smaller batch |
| No captions on the video | "Subtitles are disabled", "No transcripts were found" | Not fixable; stays failed |
| Video private, removed or restricted | "Video unavailable", "This video is private" | Not fixable; stays failed |
| Network, proxy or VPN problem | "proxy", "timed out", "connection" | Check VPN and proxy; retry |
| No reason recorded | an empty error | Re-run the step and read its log |
| Other | anything else | Read the raw text; if it repeats, add a group |

Groups are chosen by keyword on the stored text (`api/batch_jobs/failure_reasons.py`). The raw text is always shown, and
text that matches nothing is "Other", never reworded.

## API

- `GET /api/batch-jobs/failure-reasons?stage=transcripts|videos&cohort=&state=` → `{total, groups[]}`
- `GET /api/batch-jobs/failures?stage=&cohort=&state=&reason_id=&limit=&offset=` → `{total, rows[]}` (`reason_id` is the short md5 id each reason carries, so long messages never travel in the URL)
- `POST /api/batch-jobs/failures/retry` (admin) `{stage, cohort, state, group | reason_id, dry_run}` → `{matched, made_due, already_due}`. Releases the matching videos from the 30-day cooldown in `bronze.bronze_transcript_fetch_attempts`; deletes nothing. The next Backfill on the Transcripts row fetches them. Only the retryable groups (bot check, rate limit, network, not yet available, unknown, other) accept it; "No captions" and "unavailable" return 400.

Each reason line links to the YouTube video of an example failure ("Watch an example") and shows URLs in the message as links. Reasons are merged when they differ only by video id or number. Groups are chosen from the cause text (after "most likely caused by:"), so the shared opening sentence no longer puts every failure under "No captions".

Only the Videos and Transcripts stages have a breakdown. The other stages record their failures elsewhere and do not
link to this page.

## The grid of failed items (#800)

Every stage row with a red failed count (Videos, Transcripts, Analysis light, Reports light, Analysis full, Reports full)
opens `/admin/batch-jobs/failures?stage=&cohort=&state=`. The title names the stage, Filter and state in effect.
Under the reason cards (Videos and Transcripts only, because they read `transcript_file_error`) sits **All failed items**,
a grid with one row per failed video:

- Columns: video (id), title, jurisdiction, state, channel, meeting date, meeting type, error, reason group, last changed.
  Click a header to sort ascending, then descending. Only the allow-listed columns sort.
- Search (title, video id, jurisdiction, error text), reason group and state filters; page size 25, 50 or 100 with
  first, previous, next and last. Sort, page, size and filters stay in the URL (`q`, `group`, `sort`, `dir`, `page`, `size`),
  so a refresh or shared link shows the same rows.
- Click a row for the full error, every id with copy buttons, links to the video and channel, what to try for its reason
  group, and where to look (the step's log on Batch Job Status).
- The count above the grid equals the failed count on the stage row for the same scope when no search or group filter is set.

| Stage | Error column on `bronze.bronze_event_youtube` |
|---|---|
| videos, transcripts | `transcript_file_error` |
| analyses_light | `policy_analysis_error` |
| reports_light | `policy_report_error` |
| analyses_full | `policy_analysis_full_error` |
| reports_full | `policy_report_full_error` |

`GET /api/batch-jobs/failure-grid?stage=&cohort=&state=&q=&group=&sort=&dir=&limit=&offset=` returns
`{stage, cohort, state, error_column, where_to_look, total, columns[], rows[]}`. `sort` must be one of `video_id`, `title`,
`state_code`, `jurisdiction_name`, `error`, `last_updated`, `event_date`, `meeting_type`; any other value is a 422 and no request
text reaches SQL. Tests: `tests/test_failure_grid_800.py` (the SQL checks run when `TEST_PG_DSN` points at a Postgres).

## Every stage has a reason breakdown ([#1553](https://github.com/getcommunityone/open-navigator/issues/1553))

The red failed badge on the Analysis light, Reports light, Analysis full and Reports full rows used to open a page with no breakdown: `/api/batch-jobs/failure-reasons` accepted only `videos` and `transcripts`. The grid of failed items below it was fixed separately in #1557.

- `GET /api/batch-jobs/failure-reasons` and `GET /api/batch-jobs/failures` now accept every stage in `STAGE_ERROR_COLUMN`. Each stage reads its own error column: `policy_analysis_error`, `policy_report_error`, `policy_analysis_full_error` or `policy_report_full_error`. Messages are normalised the same way as for captions (video ids and long numbers merged), and the reason counts add up to the badge.
- The caption stages keep their cause groups (bot block, rate limit, no captions and so on). The analysis and report stages come back as **one group per stage**, listing every distinct message with its count, an example and an example video. Their messages are model and parser errors, so the caption causes don't apply.
- **Retry stays caption-only.** `POST /api/batch-jobs/failures/retry` refuses the analysis and report stages with a 422, and their groups are never `retryable`. Re-running an analysis is a billed Gemini call and needs the owner's yes (AGENTS.md, "GPU and paid compute").
- Tests: `tests/test_failure_reasons_1553.py`.

## A report error means a report was tried and failed ([#1570](https://github.com/getcommunityone/open-navigator/issues/1570))

Reports light showed ~11k failed videos, and almost none were report failures. The transcript-policy pipeline
(`packages/llm/src/llm/gemini/meeting_transcript_policy.py`) stamped two messages for reports it never tried:

- `No Part 2 report markdown produced (Part 1 JSON-only run)`: a Part 1-only run (no `--run-part-2`) asks for no
  report. The stamp also left out the tier, so full-tier runs wrote into the light column.
- `Skipped Part 2 — Part 1 JSON invalid`: the analysis failed, and the analysis error column already records it.

Now a report stamp is written only for a report that was attempted: a success (on the run's own tier) or a real
failure (model, network, rate limit, billing). A video whose analysis succeeded but has no report yet is pending,
not failed. A video whose analysis failed shows under Analysis errors only.

The old rows were cleared with `python -m llm.gemini.clear_report_error_noise --apply` (dry run without
`--apply`). It sets `policy_report_error` / `policy_report_full_error` to `NULL` only where the value is exactly one
of those two messages. On 2026-11-29 it cleared 10,963 light and 5,177 full rows; Reports light went from 11,100 to
137, all real provider errors. Tests: `packages/llm/tests/test_report_event_noise.py`.

The cache-based stamp backfill (`python -m llm.gemini.backfill_policy_event_stamps`) skips generated
`# Report unavailable` Markdown placeholders. It still records the analysis timestamp and can use an older
completed report if the newest file is a placeholder. Existing warehouse stamps are preserved. [#1572](https://github.com/getcommunityone/open-navigator/issues/1572)

## Discover: which jurisdictions are still missing a channel (#1592)

The red **failed** count on the Discover row opens `/admin/batch-jobs/discover-misses`, carrying the same
Filter and Scope in the URL (`?cohort=priority&state=AL`). The page title names that scope, and with no
type, status or search filter its total equals the badge it came from. The API is
`GET /api/batch-jobs/discover-misses` (`cohort`, `state`, `entity`, `status`, `q`, `sort`, `dir`, `limit`,
`offset`).

A jurisdiction is listed when it is in the badge's denominator and has no channel, the same test the badge
uses ([Stage counts](./batch-jobs-stage-counts.md), #3072, #3947). The denominator is `public.jurisdictions`
governments of four types, **counties**, **cities**, **townships** (towns and townships) and **school
districts**, where `is_government` is true or the place has a `website_url` or a known channel. A channel
counts when the scraped bronze row (`bronze.bronze_jurisdictions_<type>_scraped`) has `youtube_channel_id` or
`youtube_channel_url`, or `intermediate.int_events_channels` names the jurisdiction. The `entity` filter takes
those four values; `municipalities`, from older links, means `cities`. A database without
`public.jurisdictions` falls back to the older two-table scraped query (counties and cities), as the badge does.

Each row shows state, name, type, website (the scraped homepage, else `public.jurisdictions.website_url`),
status, when Discover last searched it, how many channel URLs it tried, and how many candidates it saw. A
government with no scraped row reads as `never_searched`.

| Status | Meaning (read from the scraped row) |
|---|---|
| `never_searched` | no `channel_checked_at` and no channel checks recorded |
| `candidates_unaccepted` | channels were found (`payload.youtube_channels`) but none was accepted |
| `site_error` | the homepage rescan recorded an error |
| `searched_no_match` | searched, nothing found |

`channel_checked_at` is added by the first Discover run (`scrapers.youtube.discover_progress`). A table
rebuilt without it (as after the 2026-11-30 bronze drop) shows "Last searched" as `—` rather than failing;
the page never alters the table.

Discover itself searches counties only (see [Batch jobs: Discover](./batch-jobs-discover.md)), so most
municipalities here stay `searched_no_match` or `candidates_unaccepted` from older runs until municipal
search exists.

## Backfill a chosen list of videos first (#1809)

`backfill_transcripts.py --video-ids-file PATH` fetches only the YouTube ids in `PATH`: one per line, with blank
lines and `#` comments ignored, and a pasted watch URL also accepted. Use it to put a priority set first, such as
the newest five meetings of every city and town. Order inside the list, the 30-day "no captions" cooldown and
`--limit` behave as in a normal run, and `--retry-failed` lifts the cooldown for the list too. A file with no valid
id stops before anything is fetched. Run only one Backfill at a time, so the YouTube request rate stays the same.

```bash
python packages/scrapers/src/scrapers/youtube/backfill_transcripts.py --video-ids-file ids.txt
```
