---
sidebar_position: 48
title: What each Batch Job Status row counts
description: Where the Discover, Videos, Transcripts, Speaker-labelled transcripts (#3493), Analysis and Reports counts on /admin/batch-jobs come from, including videos by platform (#3475), LocalView and Open Publica transcripts and Jev readings (#3005).
---

# What each Batch Job Status row counts

`/admin/batch-jobs` reads every count live from the warehouse (`pipeline_stage_report` in
`api/batch_jobs/batch_job_db.py`). Until #3005, three rows counted only the old YouTube → Gemini stamps on
`bronze_event_youtube`. They missed most of what we hold, so the page looked weeks out of date while runs were live.

| Row | Counts | Last activity |
|---|---|---|
| **1 · Discover** | Governments we hold a meeting video for, or whose channel we know, out of all governments of each type: **Counties**, **Cities**, **Towns and townships**, and **School districts** ([#3072](https://github.com/getcommunityone/open-navigator/issues/3072), [#4228](https://github.com/getcommunityone/open-navigator/issues/4228)). The line under the bar splits the total into three: with a video or channel, searched with nothing found, and not searched yet. Each denominator counts rows in `public.jurisdictions` where `is_government` is true, or the place has a `website_url`, a known channel or a video, leaving out Census-designated places and statistical townships with no government. The rest show as "no video yet" in grey: that's not a failure. A line shows the Open Publica places, whose meetings need no channel. They aren't added to the headline. | A channel found, a finished search, or a website check (`site_checked_at`, [#4593](https://github.com/getcommunityone/open-navigator/issues/4593)); while Discover runs, also its log |
| **2 · Videos** | Every meeting video held in the Filter, each once, shown as a full count of videos held with no bar or percentage (it has no target), with a line per platform: YouTube, Granicus, CivicClerk / CivicPlus, Cablecast, Swagit, Facebook, Vimeo, a city's own site, and Open Publica meetings whose source isn't given ([#3475](https://github.com/getcommunityone/open-navigator/issues/3475)). See [Videos by platform](#videos-by-platform). | A catalog or caption stamp |
| **3 · Transcripts** | Every transcript held for meetings in the Filter, with a line per source: YouTube captions we fetched, LocalView, Open Publica, and archive.org ([#5706](https://github.com/getcommunityone/open-navigator/issues/5706)). An Open Publica or archive.org meeting that also has a YouTube transcript counts once. The total adds attempted YouTube videos that still have no transcript. | The newest transcript of any source |
| **4 · Speaker-labelled transcripts** | Meetings we know the speakers of, each meeting once, out of the Transcripts row's total ([#3493](https://github.com/getcommunityone/open-navigator/issues/3493)), with a line per source: Gemini, Open Publica's voices, the names our rules add to them, and VidNavigator ([#5706](https://github.com/getcommunityone/open-navigator/issues/5706)). See [Speaker-labelled transcripts](#speaker-labelled-transcripts). The row has no Run button: a paid Gemini batch starts only on the owner's yes. | The newest label from any source. Its "Overdue" follows Gemini alone |
| **5 · Analysis light** | Meetings with a Jev reading (screen, topic lean or proposition) or a lite Part 1 stamp, each meeting once. A line shows each kind. | The newest reading of either kind |
| **6 · Reports light** | Lite Part 2 stamps out of lite Part 1 stamps | A Part 2 stamp |
| **7, 8 · Full** | Deep Part 1 and Part 2 stamps | A full stamp |

## Discover: why it sat at 3%, and the three counts

Until #4228 the row counted only places with a channel saved on their scraped row or in `int_events_channels`. A
Discover run loads a place's videos without writing that channel, and `int_events_channels` changes only when dbt
builds it, so the row stayed at 1,593 of 52,565 for a week while videos for about 1,050 more places were loaded.

- **With a video or channel:** a known channel, or a meeting video in the tables the loaders write
  (`api/batch_jobs/held_places.py`): YouTube, Open Publica, hand-saved recordings, and platform meetings that have a
  video link. It moves as soon as a video is loaded. LocalView isn't in the list: its rows carry no place.
- **Searched, nothing found:** a finished search is stamped (`channel_checked_at`) and we hold neither.
- **Not searched yet:** no stamp. A place whose search was skipped because the daily YouTube searches ran out stays
  here, and so does one that only had its likely handles guessed in May 2026. A run starts with these places.

The list behind "no video yet" uses the same tests, so its total and its "Never searched" count match the row.

When a running Discover has used up the day's YouTube searches, the row says so (`launch_steps[].note`). The run keeps
reading government websites, and searches start again by themselves after midnight Pacific time.

Local warehouse, 2026-12-16: 5,026 of 52,831 places with a video or channel, 2,309 searched with nothing found, 45,496
not searched yet. Many videos come from few places, which is how we hold hundreds of thousands of videos for 1 place in
10. The Census counts about 91,000 local governments; about 39,300 are special districts, which this row leaves out.

## Discover: pace and ETA

([#4593](https://github.com/getcommunityone/open-navigator/issues/4593)) The Discover row has its own pace and ETA,
like the transcripts row, but counted in places, not files:

- **Places left** is the row's "not searched yet" count for the scope shown.
- **The pace** is places whose search finished (`channel_checked_at`) in the last 24 hours (`searched_24h`). The
  YouTube API allows only so many searches a day, so the window is a whole day: one quota allowance, not the burst
  just after midnight.
- **When today's searches are used up**, the pace stays the last 24 hours, and only the note changes: it says searches
  resume after midnight Pacific. Today's count since midnight Pacific (`searched_today`) is not the day's allowance. A
  run keeps stamping places whose own website gives the channel after the quota runs out, and the 24-hour window
  always holds today's, so today's count can only understate the pace.
- **A state's ETA** assumes the run comes back to that state, because the run works one state at a time; its note
  says so.
- **No pace, no ETA.** With no search in the window, the row shows "—" and says why. It never shows a made-up time.
- **Long ETAs in plain words:** minutes and hours under 2 days, then whole days ("3 days"), then "over a year".
- **Expanded row:** seconds per place and the last place finished, from the tail of the running
  `launch_discover_*.log` (the gap between "Discovering YouTube channels for ..." lines; pauses of an hour or more
  are left out). This counts every place the run works through, searched or skipped for quota, so it is the run's
  speed, while the ETA counts only finished searches.

The API fills `searched_24h`, `searched_today`, `rate_per_hour`, `eta_hours`, `eta_basis` (`last_24h`, `done` or
empty) and `eta_note` on each Discover row (`api/batch_jobs/discover_eta.py`), and `seconds_per_place`,
`last_place` and `last_place_at` on the running Discover step of `GET /api/batch-jobs/launch`. The page words them in
`web_app/src/components/batch/discoverPaceLogic.ts`.

Why Last activity lagged: Discover's clock read only `discovered_at` and `channel_checked_at`. With the day's
searches used up, a run still checks each place's website but stamps only `site_checked_at` (the search wasn't done),
so the clock stopped until the next channel was loaded. It now reads `site_checked_at` too, and while Discover runs
the column also follows its log, so it moves even when the page shows its saved copy.

Local warehouse, 2026-12-18 10:58 CST, national, with the day's searches used up at 08:03 CST: 84,415 places not
searched yet, 216 searched in the last 24 hours (131 since midnight Pacific; stamps kept landing after the quota ran
out, 7 in the 09:00 hour and 5 in the 10:00 hour). At the last 24 hours' rate that is about 9,379 hours, or 391 days:
"over a year".

## Speaker-labelled transcripts

Captions and LocalView transcripts don't say who is talking, so a resident can't be told from an official. Four
sources do, and row 4 has a line for each ([#5706](https://github.com/getcommunityone/open-navigator/issues/5706);
`SPEAKER_SOURCES` in `api/batch_jobs/batch_job_db.py`):

| Line | Table | What it says | Out of | Runs |
|---|---|---|---|---|
| Gemini audio pass | `bronze.bronze_meeting_pass2_turn` | Each turn's speaker label, role, start time and words | YouTube and LocalView transcripts | Every night, a small free batch |
| Open Publica, voices told apart | `bronze.bronze_openpublica_transcript` with segments | A speaker number on every segment | Open Publica's own transcripts | Every night, with its transcripts |
| Open Publica, names added by our rules | `bronze.bronze_openpublica_speaker_name` | A name or role for some of those numbers ([how](speaker-names-from-self-introductions.md)) | The line before it | Every night, right after |
| VidNavigator, who spoke | `bronze.bronze_vidnavigator_speaker_read` | A list of who spoke, with a quote each. Not a label on every turn | The 1,046 videos it was asked about, most of them archive.org copies we hold no transcript of | One run, 16 and 17 December 2026 |

- **The headline counts a meeting once.** A meeting with labels from two sources is one meeting
  (`public.meeting_source_map.meeting_key`), so the lines add up to more than the headline. A meeting the map doesn't
  hold counts under its own id. Its place is the map's, else `public.meeting_reading`'s, its YouTube video's or its
  archive.org copy's; one with none counts in the national (ALL) row only.
- **Only Gemini can be late.** It always has meetings waiting, so a day with none is a failure, and the row's "Overdue"
  and the phone alert follow Gemini's own line. Open Publica adds nothing on a night with no new meetings, and a
  source that ran once says so.
- **Counts only.** VidNavigator's answers and Open Publica's names include residents. They stay in bronze; the page and
  its API never read or show a name.
- **Loading VidNavigator's answers:** `python -m ingestion.youtube.vidnavigator_speakers load
  data/cache/vidnavigator_speakers` lands each saved answer whole, one row per video. It is safe to run again.

## Videos by platform

Until #3475, row 2 showed YouTube caption fetches: `transcript_download_at` out of that stamp plus
`transcript_file_error` on `bronze_event_youtube`. That wasn't a count of videos. Most of the stamps (101,666 of
162k on 2026-12-13) are on videos whose transcript came from LocalView, and Open Publica's meetings, most of them not on
YouTube, were left out. So Transcripts, which counts every source, read 366k under a Videos row of 163k.

Row 2 now counts each video once (`_held_videos_by_state`):

- **YouTube:** every video catalogued in `bronze_event_youtube`, else listed by LocalView
  (`bronze_events_localview.datasource_id`), else with a row in `bronze_event_youtube_transcript` (3 videos).
- **Open Publica:** each meeting in `bronze_openpublica_meeting`, placed through the crosswalk, by the host of its
  `source_url`: Granicus, CivicClerk / CivicPlus, Cablecast, Swagit, Vimeo, Facebook, YouTube, or a city's own site
  (NYC Council's viebit, Seattle Channel). One with no `source_url` is "source not given". A meeting whose YouTube
  video is already counted above is skipped. We hold Open Publica's transcript, not the video file: its `video_url`
  is an archive.org copy (Swagit's own link for Swagit).
- **Saved by hand:** `bronze_manual_recording` by its `platform` (Facebook, #3465), placed through
  `public.jurisdictions`.

The Transcripts total still adds attempted YouTube videos with no transcript, so it isn't videos held: catalogued
videos we haven't tried yet aren't in it. The YouTube caption-fetch failures stay on the Transcripts row's failed
count. The count takes 5 to 8 s on a warm local warehouse (up to about 30 s cold) and is held for two minutes like
the others.

Local warehouse, 2026-12-13 (national): 433,074 YouTube, 43,206 Granicus, 5,738 CivicClerk / CivicPlus, 3,694
source not given, 3,232 Cablecast, 2,187 Swagit, 258 city sites. No Facebook or Vimeo yet.

## Sources

- **Transcripts:**
  - `bronze_event_youtube_transcript`. `transcript_source = 'localview'` is LocalView; every other source except
    the `tombstone:` / `excluded:` markers is a YouTube caption.
  - `bronze_openpublica_transcript` (`status = 'ok'`), placed through `gold.openpublica_jurisdiction_crosswalk`.
  - `bronze_internet_archive_transcript` (`status = 'ok'`), placed through `public.meeting_internet_archive`. One whose
    YouTube video already has a transcript is left out. The video is the matched one, else the 11 characters an
    archive.org name ends with. Its 24-hour count is also on its own line, so the phone alert can leave it out.
- **Readings:** `bronze_transcript_screen_jev`, `bronze_transcript_topic_lean_jev`,
  `bronze_transcript_proposition_jev`, and `bronze_event_youtube.policy_analysis_at`.
- **A video's state:** `bronze_event_youtube`, else LocalView (`bronze_events_localview.datasource_id` is the YouTube
  id). Three transcripts have neither. State-less rows count in the national (ALL) row only.

## Filters

A jurisdiction Filter, such as Data centers, matches `bronze_event_youtube.jurisdiction_id` and the Open Publica
crosswalk. A LocalView-only video carries no jurisdiction, so it's left out under such a Filter rather than inflating
it (#683). A state Filter, such as Priority states, uses the resolved state.

## Speed

Three of the counts read whole tables: the readings take about 5 s, the speaker sources about 5 s and the transcripts
about 2 s on the local warehouse. The page polls every few seconds while a run is live, so each count is held for two minutes
(`_cached_counts`), and the speaker sources, which move once a night, for ten. Videos, failures and the YouTube stamps stay uncached.

## The pace on the row

While a stage runs, its row shows the run's pace and estimated finish next to the count, for example
`1.7k / 35.2k places · 5% · 49/hr · done in ~28.5d` ([#3689](https://github.com/getcommunityone/open-navigator/issues/3689)).
A slow run (Discover took 35 hours for 1,713 places) is visible without expanding the row. The pace is the same live
seconds-per-file the expanded row uses, so it turns amber and slows every tick once the stage is stalled. A stage with no
pace yet shows none. Code: `stagePaceLabel` in `web_app/src/lib/batchStagePace.ts`, tested in `batchStagePace.test.ts`.
Discover shows places searched a day and its own ETA instead (see [Discover: pace and ETA](#discover-pace-and-eta)).

## Times and zones

Every time the page shows (Last activity, last file, the pace, "stalled" and the ETA) comes from the API as UTC
ISO text ending in `+00:00` ([#3343](https://github.com/getcommunityone/open-navigator/issues/3343)). The
warehouse session zone is `America/Chicago`, and the stage stamps (`created_at`, `last_updated`,
`transcript_download_at`, the analysis stamps) are `timestamp without time zone`, so they hold Chicago wall time.
The API reads them in the session zone (`SHOW TimeZone`, `_session_tz`) and converts them in `_iso_ts`. Before
that, they went out with no zone, and an Eastern browser read every stamp as an hour old. Transcripts then showed
"stalled" with an ETA of months while files were landing every 20 seconds.

## Local warehouse, 2026-12-09 (national)

- Transcripts: 362,468 held (54,301 YouTube captions, 246,447 LocalView, 61,720 Open Publica). The row had shown
  156k.
- Analysis light: 46,202 meetings (40,795 with a Jev reading, 8,062 with a lite stamp). The row had shown 8k.
- Discover: 1,387 of 35,185 places with a channel, plus 742 Open Publica places.

## The daily Gemini audio pass on the free keys

([#3973](https://github.com/getcommunityone/open-navigator/issues/3973)) Free Gemini quota resets at midnight
Pacific and is lost if unused. The daily run starts at **00:30 America/Los_Angeles**, after the reset,
from a systemd user timer on the warehouse machine (`packages/llm/systemd/gemini-free-daily.*`, 2026-12-20; see "The
timer" below). Until then a hand-started worker ran it, and a reboot at 23:46 CST on 2026-12-17 killed it while it
waited for the reset, so no free reads ran on 12-18 or 12-19.

- One meeting at a time, on one key at a time (owner, 2026-12-16): each key tagged `GEMINI_KEY_TIER_n=free`, in number
  order, is used until its daily quota is gone, and only then does the next one start. An untagged key counts as paid and is never used, and
  the run refuses to start with a paid key. It never calls Claude, and every call is billed 0.
- Order: unread 2026 data-center meetings first, those with public-comment wording ahead of the rest, then other
  meetings by side-or-vote score.
- A key answering HTTP 402 is set aside and named in the report, and its meeting is the next key's first. A key
  stops only on its daily quota or a 402. When every key has stopped, the next day's run carries on.
- Three failures in a row don't end the run: it pauses 15 minutes and goes on with the same key (owner, 2026-12-15). Google answers
  "unavailable" for long spells at night.
- Each meeting runs in its own process. It is ended when it has saved nothing for 10 minutes (a live call saves its state
  every 10 seconds), and in any case after 45 minutes, or the meeting's length if longer. A time-out or a crash counts
  as "unavailable" (#5214).
- An "unavailable" meeting goes to the back of the queue and is tried again later in the run, three tries in all.
  A request that is itself wrong isn't tried again; the report lists both.
- A meeting Google won't read (copyright, no permission) also goes to the back of the queue, and causes no pause until 10
  in a row are refused. Once the same part has been refused 3 times, the meeting is left out of later runs (#5214).
- No meeting starts until Gemini's host answers; the run looks again every minute.

```bash
python -m llm.gemini.free_daily --dry-run --meetings meetings.json   # lists key names and the meeting order
python -m llm.gemini.free_daily --meetings meetings.json             # the run
```

A meeting that already has a finished transcript (`transcribe-*.txt` under `data/cache/gemini_audio/<video_id>/`) is
left out, so the timer can read the same list every day. A meeting with only some slices saved stays in, and its saved
slices are reused.

Code: `packages/llm/src/llm/gemini/free_daily.py`, tests `packages/llm/tests/test_free_daily_3973.py`.

### Lost days

([#5214](https://github.com/getcommunityone/open-navigator/issues/5214)) No transcript was finished on 2026-12-22 or
12-23. Two frozen calls held the run for 17 hours, then a reboot ended the next run after three minutes and nothing
started it again. Besides the rules listed for the run, `gemini-free-watch.timer` runs
`python -m llm.gemini.free_daily_watch` every 30 minutes. It calls no model.

- It starts `gemini-free-daily.service` when it isn't running, a free key has quota left and a meeting is waiting. It
  leaves 00:00 to 00:30 Pacific to the daily timer.
- It sends one [phone alert](job-alerts.md) when no transcript was finished for 3 hours while quota was left, and one
  when transcripts come in again. Time the machine was off doesn't count.
- It does nothing while `gemini-free-daily.timer` is off. Stopping only the service lasts until the next check.

Why 3 refusals: of the clips saved up to 2026-12-23, none of the 19 refused for permission was ever read later, and
12 of the 54 refused for copyright were, 11 of them by the third try.

See what it would do now: `python -m llm.gemini.free_daily_watch --dry-run`. Its state is in
`data/cache/gemini_free_daily/watch.json`, its log in `journalctl --user -u gemini-free-watch.service`. Tests:
`packages/llm/tests/test_free_daily_lost_days_5214.py`.

### The timer

Each day it first rebuilds `data/cache/gemini_free_daily/meetings.json` with `python -m llm.gemini.free_daily_list`,
then runs the pass on it, then `python -m llm.claude.load_pass2 --pass1-unread` (it calls no model), and appends all
three to `data/cache/gemini_free_daily/free_daily.log`, where the [job alerts](job-alerts.md) see it. If the machine
was off at 00:30 Pacific, the run starts when it is back.

**The list** (2026-12-20). `free_daily_list` reads the free side-or-vote scores (`llm.claude.side_vote_score score`
output: `data/cache/overnight_20261214/score/*.jsonl`, and any newer files in `data/cache/side_vote_score/`) and keeps
the unread 2026 YouTube meetings: no Pass 1 transcript, no read in `bronze.bronze_meeting_pass2_turn` or
`gold.meeting_reading`, a place, and at least 10 minutes. Each row says whether the data-centers topic was heard
(`data_center`), whether there was public speaking near the topic (`public_comment`) and its `score`, which is the
order `free_daily` reads them in. For a data-center meeting both come from the data-centers topic; for any other, from
its best-scoring topic. It reads only the local warehouse and refuses any other database. If the rebuild fails or keeps nothing, the old list stays. On 2026-12-20
the list held 6,256 unread 2026 meetings (545 on data centers, 2,897 with public comment; about 12,600 hours of
video), about three weeks of free quota at the 35 hours of video an hour the free run reads. Meetings captioned after 2026-12-14 stay current via `side-vote-score-nightly.timer` (`00:00` Pacific, 30 minutes
before `gemini-free-daily.timer`), which runs `python -m llm.claude.side_vote_score_nightly` to score only new
`(video_id, topic_slug)` pairs not already in `data/cache/overnight_20261214/score/*.jsonl` or
`data/cache/side_vote_score/*.jsonl` and writes `data/cache/side_vote_score/<YYYY-MM-DD>.jsonl` (#4931). It makes no
model call. Install both timers with `python -m core_lib.systemd_units install`.

| Step | Command |
|---|---|
| Install | `mkdir -p data/cache/gemini_free_daily && cp packages/llm/systemd/gemini-free-daily.* ~/.config/systemd/user/ && systemctl --user daemon-reload && systemctl --user enable --now gemini-free-daily.timer` |
| See when it runs next | `systemctl --user list-timers gemini-free-daily.timer` |
| Run it now | `systemctl --user start --no-block gemini-free-daily.service` |
| See how the last run went | `systemctl --user status gemini-free-daily.service` and `tail data/cache/gemini_free_daily/free_daily.log` |
| Stop it | `systemctl --user disable --now gemini-free-daily.timer` |

The keys are used one at a time (owner, 2026-12-16): a second run started beside another ends at once, by a lock on
`data/cache/gemini_free_daily/run.lock` (#5214).

**Free transcripts reach the count without a paid read.** After the run, load the new transcripts' turns:

```bash
python -m llm.claude.load_pass2 --pass1-unread --dry-run   # counts the turns of unread Pass 1 transcripts
python -m llm.claude.load_pass2 --pass1-unread             # loads them with any new Pass 2 reads
```

For a meeting with no Pass 2 report loaded, it takes the transcript Pass 2 would read (the newest
`transcribe-*-snapped.txt`) and numbers its turns the same way (T1, T2 ...), into `bronze.bronze_meeting_pass2_turn`.
A meeting whose compare step hasn't written a snapped copy is left out until it does. A later read of the same
transcript upserts onto the same rows. Row 4, "Speaker-labelled transcripts (Gemini)", counts these meetings, but
nothing unread is served: `meeting_reading_turn` and the other marts join turns only to a meeting's latest passed
read. It calls no model. Tests: `packages/llm/tests/test_load_pass1_unread_3973.py`.

## Transcripts reach the database as they finish

The daily free-key run writes `transcribe-*.txt`, and the loader reads the copy lined up with the captions
(`-snapped`). After 17 December 2026 nothing made that copy, so none of the new transcripts loaded. Now the loader
lines up any finished transcript that has captions, and the daily run loads each meeting when it finishes. A meeting
with no captions stays unloaded. The batch page row reads `data/cache/gemini_free_daily/free_daily.log` via
`GET /api/batch-jobs/launch/log?step=speakers`.

## Daily status reporting, triggers, and 24-hour counts

- **Daily triggers & Dagster strip:** a collapsible summary above the stage table lists the active `systemd` user
  timers (`discover-watch` local daemon, `youtube-new-videos`, `gemini-free-daily`, `openpublica-nightly`,
  `topic-nightly`, `coverage-report`) and links to the local Dagster UI (`http://127.0.0.1:3100`), noting that Dagster
  schedules default to **STOPPED** so they do not double-run alongside the timers.
- **Per-stage trigger and 24h status badges:** each row shows how it is triggered (`continuous`, `scheduled`,
  `manual`, or `opt-in`) and a 24-hour status badge (`Running now`, `Ran in last 24h`, `Due soon`, `Overdue`,
  `Blocked · N errors (24h)`, or `Manual · no daily timer`) derived strictly from `last_at`, live running state,
  and 24h error counts.
- **Real rolling-24h counts on national `ALL` rows only:** `_stage_added_24h_all` in `api/batch_jobs/batch_job_db.py`
  populates optional `StageReportRow.added_24h` (`videos` from `bronze_event_youtube.loaded_at`, `transcripts` from
  `bronze_event_youtube_transcript.created_at` excluding `tombstone|excluded` plus deduplicated `ok` rows from
  `bronze_openpublica_transcript.fetched_at`) and `StageReportRow.discover_found_24h` (distinct non-blank
  `jurisdiction_id` values whose first video in `bronze.bronze_event_youtube`, `MIN(loaded_at)`, landed in the
  last 24h, excluding places with any pre-migration-113 `NULL` `loaded_at` — Discover loads videos directly without
  always stamping `youtube_channel_url` on the scraped tables, #4228). Cohort-filtered
  views omit warehouse-wide 24h counts so scopes are never mixed. Stages without a 24h API count show
  `24h % change not yet in API` rather than a stand-in number.
- **Read-only free Gemini log tail:** `GET /api/batch-jobs/launch/log?step=speakers` (used by row 4, with
  `step=gemini-free-daily` also supported) tails `data/cache/gemini_free_daily/free_daily.log`. Both are
  intentionally excluded from `_LAUNCH_STEPS`, so `/launch` cannot start a paid Gemini run. When
  `free_daily.log` has a live writer, `_launch_step_statuses()` reports a read-only `gemini-free-daily`
  running entry so row 4 displays `Running now` and updates its `Last activity` clock live (with no Stop
  button), and `_stage_added_24h_all()` populates `added_24h` for `transcripts_diarized` from
  `bronze.bronze_meeting_pass2_turn` (`HAVING MAX(loaded_at) >= now() - interval '24 hours'`, #5392).
- **Stage 5 trigger accuracy (#5392):** `5 · Analysis light` is labeled `Manual Run · LLM readings` because
  `topic-nightly` only refreshes SQL/dbt keyword topics and weekly editions, not Jev or Lite Part 1 readings.

Tests: `tests/test_batch_job_daily_reporting.py`, `tests/test_batch_job_gemini_live_status_5392.py`, and
`web_app/src/components/batch/stageReporting.test.ts`.
