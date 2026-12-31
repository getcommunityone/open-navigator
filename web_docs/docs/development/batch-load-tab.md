---
sidebar_position: 47
title: Batch Job Status tabs - Extract Transform, Load, Deploy
description: The three tabs on Admin → Batch Job Status, and how the Load tab moves analyses from saved files into the gold tables (#796).
---

# Batch Job Status tabs

Issue [#796](https://github.com/getcommunityone/open-navigator/issues/796).

**Admin → Batch Job Status** has three tabs, in the order the data moves:

| Tab | What it does | Where it writes |
|---|---|---|
| **1 Extract Transform** | The YouTube pipeline: Discover, Videos, Transcripts, Analysis light, Reports light (and the opt-in full stages). Formerly "YouTube pipeline". | Analysis and report **files** under `data/cache/gemini_transcript_policy`, plus progress stamps |
| **2 Load** | Loads the saved analyses into the database and rebuilds the gold tables. | Local warehouse only |
| **3 Deploy** | Publishes the local serving objects to production. Formerly "Prod deployment". | Neon prod, and optionally HuggingFace |

Deep links: `?type=load` and `?type=deployment` (tab 1 has no parameter).

The Admin area opens on Batch jobs (#888). Its tabs run Batch jobs, Meeting kinds, Application links, Lighthouse
report. When a site has no stored audit, the Lighthouse report tab says so plainly; it is an empty state, not an error.

The Analysis light launch count applies per jurisdiction and selects the newest eligible videos. Existing light outputs are skipped within that selection. The dashboard’s explicit launch count takes precedence over the repository’s `.env` value for `N`. When the caller omits the count, the wrapper uses `.env` or its built-in default of 10.

## Tab 2: Load

Six steps run in order. A failing step stops the run, and **Stop** ends the running step.

0. **Prepare video names - dbt** (#843) runs `dbt run --select stg_youtube__event`. The promotion step reads each
   video's jurisdiction name from that staging view (#501), and nothing else in a Load run builds it. When the view
   was missing (never built, or dropped when its upstream `bronze.bronze_event_youtube` or `intermediate.int_jurisdictions`
   table was recreated/migrated) promotion failed with a bare `relation "staging.stg_youtube__event" does not exist` and
   the rest of the run was skipped. Since #4821, `load_youtube_rows` turns that `UndefinedTable` into a message naming
   `dbt run --select stg_youtube__event`. It is one view, so the
   step takes seconds. Its row shows dbt counts like "Rebuild gold", and the run header adds the dbt steps
   together.
All dbt steps use the profile in `dbt_project/profiles.yml` when that file exists (#875), the same one
`./scripts/dbt.sh` uses, so a Load run and a run by hand write to the same database. An explicit `DBT_PROFILES_DIR`
in the environment wins. Each dbt step's log starts with the profiles directory it used.

1. **Promote events - videos → civic_event** (#827) runs
   `python -m ingestion.youtube.promote_to_c1_event --local-warehouse`. An analysis can only be stored against an event
   row, so this step gives every analysed video one before the load looks for it. Without it those analyses are
   skipped as `no_event`. It upserts on the video id, so running it again changes nothing. It promotes only videos
   that have an analysis stamp and a date, never the raw scrape. `--local-warehouse` makes it write to the database
   the loader uses (`NEON_DATABASE_URL_DEV`, else `localhost:5433`) and never to `NEON_DATABASE_URL`; without that
   flag the command's own default can resolve to production. Untick the step to skip it.
2. **Load analyses - files → bronze** runs `python -m llm.enrichment.load_analysis_cache_to_bronze`. It reads the saved
   `02_analysis/*.json` files and upserts them into `bronze.bronze_events_analysis_ai`. It only reads files; it never
   moves, renames or deletes one.
3. **Rebuild gold - dbt** runs
   `dbt run --select int_preferred_event_analysis+ bronze_decisions_from_ai+` plus every other `bronze_*_from_ai`
   model that reads the analysis table (meetings, topics, places, persons, organizations, bills, financial items,
   causes, public participation). Those bronze models read the analyses the load step just wrote, and the marts read
   them, so they have to be refreshed in the same run (#836). Before, they were not: `event_meeting`, `event_topic`
   and the rest were rebuilt from bronze tables the step had not refreshed, and `public_comment` failed outright.
   They are selected **without** their descendants, because the descendants of the persons, places and organizations
   models include the whole MDM clustering (about 50 more models), which a load should not rebuild. A new
   `bronze_*_from_ai` model must be added to the step; a test fails until it is. That rebuilds
   `event_decision`, `event_meeting`, `event_topic`, `event_place` and the other marts that read the analysis, then the
   `on-run-end` hook refreshes the `public` views the website reads.
4. **Assign to policy questions - embeddings** (#885, #2007) runs
   `python -m llm.policy_questions.assign_instances --embed --local-warehouse`. It embeds any new or changed decisions
   locally (`embed_instances`, no LLM calls) into `bronze.bronze_pq_embedding`, seeds missing unit centroids for curated
   featured questions from their embedded exemplars into `bronze.bronze_question_centroid` (also populated on full
   re-cluster by `cluster_questions`), skips decisions already mapped in `bronze.bronze_question_instance`,
   `curated_question_instance`, or `public.question_instance`, then matches each remaining unmapped decision to
   the nearest stored question centroid in its coarse theme (`assign_instances`) and upserts matches into
   `bronze.bronze_question_instance`. Decisions whose best similarity is below the threshold (`below_threshold`) or
   whose coarse theme has no stored centroids yet (`new_theme`) are counted as **unassigned** and listed in the step's
   drill-down rather than forced into a wrong question; they wait for the next full re-cluster. `--local-warehouse`
   uses `llm.policy_questions.db.local_warehouse_url()` (`OPEN_NAVIGATOR_DATABASE_URL`, else `NEON_DATABASE_URL_DEV`),
   matching promotion and the analysis loader so it can never fall back to `NEON_DATABASE_URL`.
5. **Rebuild question marts - dbt** (#885, #2007) runs `dbt run --select stg_question_instance+`. `stg_question_instance`
   deduplicates on `instance_id` (curated rows winning on collision), then refreshes
   `question_instance`, `int_policy_question_rollup`, `policy_question`, `policy_question_trend`,
   `meeting_question_link`, and the browse count marts, then the `on-run-end` hook refreshes the `public` views so
   question pages and their header rollups match the newly assigned decisions.

The **Dry run** box logs the commands without running them. The Load tab has no production switch: it never touches
production. A real **Deploy** still needs `DEPLOYMENTS_ALLOW_LAUNCH=1` on the API.

The dbt executable is found in this order: `DBT_BIN`, `dbt_project/.venv_dbt/bin/dbt`, `.venv-dbt/bin/dbt`,
`dbt_project/.dbtenv/bin/dbt`, then `dbt` on the PATH.

Load and Deploy are separate job kinds: one of each can run at the same time, but two of the same kind cannot, and a
job never mixes the two kinds.

## Counts and the drill-down (#823)

Each step of a Load run records what it did, and the tab shows it the way tab 1 shows its stages.

| Where | What you see |
|---|---|
| A run's header | `N files read · N loaded · N skipped · N file errors`, `N assigned · N unassigned`, then `N of N models built` once dbt has run |
| A step's row | count chips: videos, events, recordings for promotion; read, loaded, skipped, errors for the loader; embedded, assigned, unassigned for policy-question assignment; models, built, skipped, failed for dbt |
| An opened step | every reason with its count and what to do about it, a search box, and a paged table of the items: outcome, reason, file (with a link to the video), and the error text |

Click a reason to filter the table to it. Errors are listed before skips, in the reasons and in the table. The log tail stays below the table.

A step shows **No counts recorded for this run** when it left no result: runs from before #823, dry runs (no command
is executed), and a step that crashed before it could write. It never shows zeros it did not measure.

How it works:

- The loader takes `--result-json PATH` and writes its counts plus one entry for every file it did **not** load. The
  job runner passes the path, `data/cache/batch_jobs/deployments/<job_id>_load-analysis.result.json`, next to the log.
- The question-assignment step takes `--result-json PATH` and writes its counts (`embedded`, `assigned`, `unassigned`)
  plus one entry for every decision left unassigned (or any embedding/assignment error) to
  `data/cache/batch_jobs/deployments/<job_id>_assign-questions.result.json`.
- After each dbt step, the runner reads dbt's own `dbt_project/target/run_results.json` and writes
  `<job_id>_dbt-gold.result.json` (plus `<job_id>_dbt-staging.result.json` and `<job_id>_dbt-questions.result.json`)
  with each model that failed or was skipped and dbt's message. If that file is older
  than the step (left by another dbt run), nothing is recorded.
- The same finish also writes `bronze.batch_job_run` (the command, status, and duration), one
  `bronze.batch_job_run_dbt` row (selector, target, invocation id, project dir), and one
  `bronze.batch_job_run_step` row per node. The tab shows that duration, and the node list when
  the step is opened. A run with no stored duration shows an em dash. Ad-hoc `dbt` commands
  typed at a shell are not in this table. See [Batch job run history](./batch-job-run.md).
- `GET /api/deployments/{job_id}/result?step=&outcome=&reason=&q=&limit=&offset=` serves a step's counts, its reasons
  with counts, and the filtered, paged items.

### When the loader fails the run

A file that cannot be read, for example an empty analysis file, is counted and listed as an error but does not fail
the step, so one bad file no longer stops the dbt rebuild for every other analysis. Before #823 any unreadable file
failed the step and dbt was skipped.

**What to do about "File could not be read".** The file is the saved output of the analysis step, so there is
nothing to download again. It is usually empty because a run was interrupted while writing it. The analysis stage
treats an empty or non-JSON file as not analysed (#825), so the next analysis run for that jurisdiction redoes the
meeting and overwrites the file; then run the load again. The redo is one more paid model call, made only by a run you
start.

The loader exits non-zero, which stops the run before dbt, when:

- a **database write fails**;
- the **cache folder is missing**;
- files were unreadable **and nothing loaded at all** (a broken mount or permissions, not one bad file);
- the run itself raises.

Two cases still finish as "completed" and are worth a look when the counts seem wrong: every file skipped as
`no_event` (no events have been promoted), and a `--tier` run, where files of the other tier are not counted as read.
The counts are written even when the run raises partway, so the tab shows how far it got.

## What the load skips

The load only reads files. It never moves, renames or deletes one, and a skipped file stays where it is. A file is
skipped, and counted by reason, when:

| Reason | Rule |
|---|---|
| `policy_excluded` | the video's transcript was marked `excluded:<reason>` at analysis time (promos, news, non-meetings) |
| `junk_channel` | the channel is classified junk (`bronze_youtube_channel_classification.is_junk`) |
| `non_meeting_type` | `meeting_type` is OTHER, UNKNOWN or blank **and nothing else says it is a meeting** (see below) |
| `low_keep_score` | the Jev keep-score `P(government_meeting) + P(town_hall)` is below `--min-meeting-p` (default 0.6); human overrides to `government_meeting` or `town_hall` win, and unscreened videos are never skipped |
| `wrong_jurisdiction` | the jurisdiction id in the run metadata (or, when that id is absent, the cache folder) has a different place slug and a different Census geoid than `bronze.bronze_event_youtube.jurisdiction_id` for the video (#822). The same geoid under another slug, and the same slug under a city geoid and a county geoid, are still loaded. A video with no bronze row is not skipped |
| `no_event` | the video has no promoted `civic_event` row yet (run `ingestion.youtube.promote_to_c1_event`) |
| `no_meta` | the file has no metadata file of its own |
| `meta_mismatch` | its metadata was written for the other tier's analysis file (see below) |

### "Other" is not "not a meeting" (#829)

The scraper types a video from a few words in its title (city council, planning, zoning, school board, special,
workshop) and calls everything else `Other`. Committee meetings, commissions, work sessions and briefings all arrive as
`Other`, so that value alone says little. A video typed OTHER, UNKNOWN or blank is **loaded** when any of these says it
is a meeting, checked in this order:

1. a person marked it `government_meeting` or `town_hall` on the Meeting kinds tab;
2. its Jev keep-score is at or above the floor (`--min-meeting-p`, default 0.6);
3. its title names a public body or a meeting form: council, commission, committee, board, authority, work session,
   briefing, public hearing, town hall, regular or special meeting, and similar.

A person's verdict wins both ways: if someone marked the video as something other than a meeting, the title and the
score are not consulted and it is skipped. A title match does not override the other rules, so a junk channel, an
excluded transcript or a low Jev keep-score still skips it.

The loader's summary line counts how many `Other` videos were kept by each kind of evidence. For one that is still
skipped, the drill-down's detail column shows the stored type and the title, so a real meeting that slipped through
can be spotted and marked on the Meeting kinds tab.

### Choosing which "Other" videos to analyze (#627)

The analysis step has its own, earlier filter. `python -m llm.gemini.meeting_transcript_policy` (and the browser drip)
select a jurisdiction's videos with `fetch_videos` in `llm/gemini/browser_policy_analysis.py`, which by default leaves
out every video typed OTHER, UNKNOWN or blank, to save model quota. With `--include-untyped-meetings`, which is **on by
default with `--newest`**, such a video is selected when its title matches
`meeting|council|commission|committee|board|hearing|briefing` (case-insensitive; `UNTYPED_MEETING_TITLE_RE`), so a
"Finance Committee Meeting" typed `Other` is analyzed and "Varsity Football Highlights" is not. Junk channels, excluded
transcripts and LocalView rows stay out as before, and a single `--video-id` still bypasses the filter. The list is
narrower than the loader's title rule above; `tests/db/test_fetch_videos_untyped_meetings_627.py` runs the query on
Postgres.

The first matching reason in that order is the one counted. A video with no `bronze_event_youtube` row cannot be judged
and is loaded, and counted as `unchecked_no_bronze_row`. `--no-gate` turns the skip rules off, `--tier light|full|both`
(default both) picks which files to read, and `--dry-run` reports without writing.

## Light and full never share a model

A light and a full analysis of one meeting are stored side by side, keyed by meeting and model name, so the two tiers
must use different models. Otherwise they would overwrite each other. The rule is now enforced:

- a **full** run stops before calling any model when it would run on the light tier's model (`LIGHT_MODEL`, default
  `deepseek-flash`; an empty `LIGHT_MODEL` means the Gemini default);
- a **light** run stops when it would run on `FULL_MODEL`, if that is set.

The run metadata now carries the tier in its name too: `<stem>.meta.json` for light and `<stem>_full.meta.json` for full,
and it records `analysis_tier`. Before this change a full run wrote over the light run's metadata. Files written that
way are detected by the loader (the metadata lists the other tier's analysis file) and skipped as `meta_mismatch`,
never paired with the wrong analysis.

Only the tier is compared, not the file name (#820). When a meeting's date or title is corrected, its analysis and
metadata are renamed together and the path stored inside the metadata keeps the old name; that is still the file's
own record, so it loads. Before #820 any name difference was skipped, which dropped 49 renamed analyses in one run.

## The cache repair tool no longer deletes

`transcript_cache_paths._safe_move` (layout migration and basename repair) used to delete the older of two files that
map to the same name. It now moves that file into a `_superseded/` folder next to it, so no analysis is lost. A name
already taken there gets the file's modified time added.

## A launch that dies without an exit status (#3414)

`GET /api/batch-jobs/launch` includes `launch_steps`. Each step has `state` (`running`, `exited`, or `vanished`) and `ended_reason`.

`vanished` means the pid is gone and the launch left no numeric exit code. The page says **Stopped: the process ended without an exit status**, with the time, and a **Resume** button. The last log line is on its own line in grey, without its time, level and module, so a job's last good news isn't shown in red (#3902). A step that is still running but quiet stays on the inactivity warning. A dead one does not.

**A job started outside the page (#3902).** `launch.json` only lists jobs the page started. For a step with no live row there, the API checks whether a live process holds the step's newest `launch_<step>_*.log` open for writing. If one does, the step's `state` is `running` with `ended_reason` `started outside this page`, `busy` is true, and starting a second copy is refused (409). The step is not in `running_steps`, which lists the page's own jobs. Its row still has a **Stop** button (#4228): it ends only the processes writing that log, never their process group and never the API, then writes the `.exit` record once they are gone. **Stop all** leaves jobs started outside the page running. Only that step's **Run** button is off; the other steps can still be started.

When auto-resume removes a row from `launch.json` it logs why: `process gone`, `resume limit`, or `stopped by the owner`. If the child died without writing `.exit`, the API writes one whose first line is `vanished` and whose second line is the reason. The launch wrapper also records an exit code if the shell itself is signalled. Two status polls take a lock on `launch.json` so one cannot overwrite a launch the other just resumed.

## An old log is labelled, not shown as the live one (#3967)

An open step tails its newest `launch_<step>_*.log`, whether or not that run is still going. `GET /api/batch-jobs/launch/log` now says which: `is_live` (a page launch with a live pid owns the log, or a live process holds it open for writing), `started_at` (from the log's name), `exit_code` (from the `.exit` file beside it, null while running or when the run left none) and `ended_reason`.

- **A live run's log** looks as it always did.
- **An ended run** gets one plain line above the log: "Not running. Last run: today 8:03 am, failed (exit 127)." A good run says "finished"; a run that left no exit status says "ended without an exit status".
- **A job started elsewhere.** When the log's run has ended but the step's output files are still landing (the newest file is under 10 minutes old), something the page didn't start is running, for example a captions rebuild started in a terminal that writes its own log under `data/cache/rebuild_logs/`. The line then says "A job started elsewhere is running this step. The log below is from an earlier run: …", so the old log isn't read as that job's log.

## A bad line in `.env` (#3966)

Videos, Transcripts, Analyze and Reports read their settings from `.env`. A line with no `NAME=` in front of it, such as a
key pasted on its own, is skipped and the job carries on. The log says which line to fix and never shows what is on it:

`WARNING: .env line 206 has no NAME= in front of it; skipped.`

Each value must fit on one line. Before this, one bad line ended every one of these steps with exit code 127.

## Still open on #796

- Storing the tier on each analysis in the database for display (a new column). It is tracked with the provenance
  footer in #798.

## A slow launch status no longer hides the Run buttons (#3695)

The page polls `GET /api/batch-jobs/launch` every 4 seconds and gives up on a call after 10 seconds. That call used to run the full dashboard totals query every time, which took 3 to 30 seconds on a busy machine, so the calls piled up and every Run, Backfill, Stop and Run all button vanished with no word.

- **Shared, short-lived totals.** The API keeps the last totals for 15 seconds. Calls that arrive while a refresh is running wait for that one refresh instead of starting their own.
- **No live launch, no wait.** When no launch process is alive, the call answers from the last totals (up to 5 minutes old) and refreshes them in the background. A failed totals query is never kept. The totals' activity time only matters to judge a live launch stalled. The very first call after the API starts still waits once, so `running` and `busy` are never guessed.
- **Stop clears the cache**, so the next poll shows the cancelled rows straight away.
- **The page says what it is doing.** Until the status has answered once, the Run column reads "Checking…", and a line above the stages says "Checking whether jobs can run…". If the first try fails it says "Couldn't check whether jobs can run." with a **Try again** button. A failed poll after a good one keeps the last known buttons.

## The first load after an API restart (#3903)

The summary's counts read every video and reading we hold, which takes 10 to 20 seconds when the database hasn't read them recently. The API keeps the result in memory, so a restart used to make the next person wait for all of it (21.8 seconds on 2026-12-15).

- **Saved copy.** The last good summary for each cohort is written to `data/cache/batch_jobs/dashboard_summary_<cohort>.json`, at most once a minute. After a restart the first `GET /api/batch-jobs/` answers from it with `from_saved: true` while new counts run. If the last try failed, `update_failed` is true and the page says it couldn't update.
- **The page says so.** It shows "Numbers from 5:20 PM. Updating…" until the stream brings the new counts. Each stage row still shows its recorded `last_at` timestamp (marked as from the saved summary on hover) instead of "No recent timestamp" (#5893).
- **Never made up.** With no saved copy, or one that is damaged, in an old format or over a week old, the call waits for the real counts. A count that failed and came back empty is never saved.
- **One count at a time.** The page's first request and its stream used to run the same counts at once. They now share one.

`BATCH_JOBS_SAVE_SUMMARY=0` turns the saved copy off.
