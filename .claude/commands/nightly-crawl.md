---
description: Run the meeting crawl, dbt rebuild and Neon publish on this machine (WSL), under the Neon size budget, then report
argument-hint: "[skip-youtube | publish-only] (default: everything)"
---

Run CommunityOne Navigator's crawl, rebuild and publish **on this machine**, then report. This is meant for a Claude Code
session started in WSL from the repo root, often driven from the owner's phone through Remote Control
(`claude remote-control --name "open-navigator WSL"`; see `web_docs/docs/development/nightly-crawl.md`). Argument:
`$ARGUMENTS`.

- `skip-youtube`: run everything except steps 3, 3b and 3e.
- `publish-only`: run step 0, then steps 5 and 6.

Follow `AGENTS.md` and `CLAUDE.md`. Rules for the whole run:

- Never print secrets (`.env` values, tokens, cookies). Check that a variable exists with `grep -c '^NAME=' .env`.
- Never change VPN or proxy settings, never delete `data/cache/`, never force-push, never touch uncommitted work.
- Run long steps in the background with a log file (`nohup … > logs/nightly-<step>-$(date +%F).log 2>&1 &`), and check
  progress by reading the log, so the session stays responsive.
- Keep the owner posted with one short line when each step finishes. Phone-sized: counts, not logs.

## 0. Preflight

Stop and report if a **hard** check fails. A **soft** failure skips only the step it affects.

- **Hard:** in the repo root; `git status --porcelain` is empty (if not, list the files and stop; don't stash or
  reset). Then `git checkout main && git pull --ff-only`.
- **Hard:** the local warehouse answers: `pg_isready -h localhost -p 5433`.
- **Hard:** `.venv/bin/python -c "import hosting.neon.sync_public_to_neon"` works.
- **Hard for YouTube (step 3):** the VPN is up. `.venv/bin/python -m scrapers.youtube.vpn_guard` prints the
  tunnel and home interfaces with masked IPs and exits 0. YouTube is only ever reached through Surfshark, never the
  home IP (#488): with the VPN off, every YouTube step (catalog, captions, yt-dlp) and
  `youtube_run_priority_states_last_n.sh` stop with **exit 5**, before any YouTube request, and a mid-run drop stops
  the run the same way after saving what it has. On exit 5, don't retry and don't set `YOUTUBE_REQUIRE_VPN=0`:
  skip step 3, run the rest, and report "Surfshark is off: connect it, then re-run".
- **Soft (YouTube, step 3):**
  - `.env` has `PROXY_USER_NAME` and `PROXY_PASSWORD` (Webshare, for the caption API);
  - `youtube_cookies.txt` exists. Warn if it's older than 7 days: a stale cookie file is the usual cause of "Sign in
    to confirm you're not a bot";
  - if `YOUTUBE_TRANSCRIPT_PROXY` is set, it must be reachable from WSL. A VPN running on Windows isn't at
    `127.0.0.1` inside WSL; it's at the Windows host IP (`ip route | awk '/default/ {print $3}'`). Say so if that's
    the problem.
- **Soft (publish, step 5):** Neon resolves. The sync's own preflight exits 3 on a VPN/DNS failure; wait 2 minutes,
  retry once, then skip publishing and report.

## 1. Agendas (Tuscaloosa, CivicClerk)

Tuscaloosa moved its meetings from SuiteOne to CivicClerk (#442, #2261). Its SuiteOne portal has redirected to the
vendor's home page since at least November 15, 2026, so step 1 no longer reads it. The SuiteOne documents already
collected (through June 16, 2026) stay in the warehouse and on the site; nothing here deletes them.

```bash
.venv/bin/python -m scrapers.platforms.run --civicclerk-tenant tuscaloosaal --jurisdiction-id tuscaloosa_0177256 \
  --state-code AL --since "$(date -d '-60 days' +%F)" --apply
.venv/bin/python -m scrapers.platforms.doctext --platform civicclerk --min-interval 1
```

The first command re-reads the last 60 days, so an agenda amended after it was first posted is picked up; meetings
already landed and unchanged are skipped. Report the meetings found (and the newest meeting date) and the texts
extracted. If CivicClerk answers 403 or 429, stop this step and report it; don't retry harder.

## 1b. Upcoming meetings from every known meeting portal (#3180)

"Coming up" on the home page needs meetings dated today or later, with their agendas. Read every known meeting portal
(`bronze_jurisdiction_meeting_source`, on a platform that has a reader) for the last 14 days and everything scheduled,
then read the new agendas' text:

```bash
nohup .venv/bin/python -m scrapers.platforms.run --known-sources --since "$(date -d '-14 days' +%F)" --apply \
  > logs/nightly-portals-$(date +%F).log 2>&1 &
# when it finishes:
nohup .venv/bin/python -m scrapers.platforms.doctext --upcoming --min-interval 1 > logs/nightly-doctext-$(date +%F).log 2>&1 &
```

The first command needs `SURVEY_DATABASE_URL` (or `OPEN_NAVIGATOR_DATABASE_URL`) set to the local warehouse; never a
Neon URL. The first full read of ~1,400 portals took 7.5 hours (11 Dec 2026), one request at a time per host. A portal that answers 403 or 429 is
recorded as blocked and not retried. Report the summary's `upcoming_meetings`, `upcoming_with_agenda_url`,
`upcoming_governments` and the portals by status. Step 4's `tag:serving` build rebuilds `topic_upcoming` from them.

## 2. Data center sites (Epoch AI, CC BY 4.0)

```bash
.venv/bin/python -m ingestion.data_centers.epoch_sites --dry-run
```

Exit 3 means Epoch renamed a column: don't load, report the headers it printed (issue #249). Otherwise run it again
without `--dry-run`.

## 2c. Homelessness conferences (CoC Alliance, #2181)

```bash
.venv/bin/python -m ingestion.conferences.cocalliance
```

One request to https://cocalliance.org/conferences/ and no cost. It lands the page's schema.org events in
`bronze.bronze_conference_cocalliance`; the `conference` and `conference_topic_link` marts are rebuilt by name
(`python -m hosting.dbt_guard -- run --select stg_cocalliance__conference conference conference_topic_link`, no `+`). It exits 0 and skips
cleanly on a 403, 429 or other non-200 (never retry); exit 1 means the page had no events (layout changed): report it.
This step never stops the crawl.

## 2d. DeFlock ALPR cameras (#2263)

```bash
.venv/bin/python -m ingestion.deflock.cameras
# only when it exited 0:
cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select stg_deflock_alpr_camera alpr_camera
cd dbt_project && .venv_dbt/bin/dbt source freshness --select source:bronze.bronze_deflock_alpr_camera
```

One file download, no cost. The loader logs the camera count and keeps its `--min-ratio 0.5` guard: exit 4 means the
file has under half the cameras of the last load (likely truncated), so skip the dbt build, report the two counts and
never pass `--force`. Exit 2 or 3 (no file, bad feed) also skips the build. Select the two models by name, never with a
`+`. This step never stops the crawl. Schedule and keys: `web_docs/docs/data-sources/deflock-alpr-cameras.md`.

## 2b. News items (GDELT bulk files)

```bash
.venv/bin/python -m ingestion.news.gdelt_gkg --resume
```

It reads every 15-minute GDELT file not landed yet, up to one hour behind the newest, and lands the stories that match
a curated topic in `bronze.bronze_news_item` (#1682). A night is about 96 files and 5 to 10 minutes: run it in the
background with a log, like the other long steps. Nothing on the site reads these tables yet, so they are not part of
the rebuild or the publish.

This step never stops the crawl. Whatever it does, go on to step 3.

- **Exit 2 with an error line that names GDELT:** it refused, answered an error or could not be reached. Don't retry
  tonight. The files already read stay landed and the next run reads the rest. Report "GDELT unavailable: nothing
  more read, the next run continues". (Exit 2 with a `usage:` line instead means the command above is wrong: that is
  a bug in this file, so report it as one.)
- **Any other failure:** report the error line and open a `bug` issue (AGENTS.md).
- A line saying "N file(s) left unread by --max-files" means it is catching up after missed nights, at most four days
  of files a run. Say how many are left.

Report the files read and the stories kept.

Then let Jev read the new headlines (#1803). This is a paid call, about 2 cents for a day's stories; the owner
approved a ceiling of $1.00 a night for the news steps on December 4, 2026, and this command stops itself at 25 cents:

```bash
.venv/bin/python -m llm.typesafe.screen_news_headlines --max-usd 0.25
```

Each story is read once. Never add `--apply-new-wording` or `--yes` here: applying a reworded question to old
stories is the owner's decision. If it fails or stops at the cap, report the line it printed and go on. Report the
number screened and the cost.

## 3. YouTube crawl and analysis

```bash
./packages/scrapers/scripts/youtube_run_priority_states_last_n.sh all
```

- Keep the script's careful defaults: `STATES=AL,FL,GA,IN,MA,MT,WA,WI`, `N=10`, `DELAY=10`, `PARALLEL=1`. YouTube
  throttles by IP address, so don't shorten the delay or add parallel caption fetches.
- The analysis calls Gemini, a paid API (not a GPU). It analyzes only new videos, with the current prompt (jobs claims
  and speaker roles, #246, #247).
- If the log says "Stopping after N consecutive blocks", or shows repeated "IP blocked" or "rate limited": don't retry
  or loop. Note the last jurisdiction and the block count, and go on to step 4 with what was saved. Blocked videos
  aren't marked done, so the next run retries them.
- The script loads the usage logs into bronze when it ends. After any other step that called a model (steps 2b, 3b,
  3c), run `.venv/bin/python -m llm.usage.load_bronze` (safe to repeat). Rebuild `llm_call_cost` and
  `llm_cost_daily` in step 4 and read the cost from `gold.llm_cost_daily` (#2072).
- Report the videos captioned and analyzed, and the Gemini cost if `packages/llm` usage reporting shows it.
- **Where the catalog's channels come from (#2749).** Per place, the scraped table (`counties-scraped` for a county,
  `municipalities-scraped` otherwise); when it has none, the union of `int_events_channels`, the channel registry and
  the place's stored channels from `bronze_event_youtube` (channels the classifier gated, or stored under more than
  one place, are left out). With `ROUND_ROBIN=0` the bulk
  `auto` source is the union of `int_events_channels`, the channel registry and the stored channels. The run prints
  "catalog: N place(s) with a channel; M with no channel from any source, left out": report M.

## 3b. News leads to the crawl (#1803)

```bash
.venv/bin/python -m ingestion.news.crawl_leads --max-places 10 --max-videos 10 --max-usd 1.00
```

It takes the top places of `gold.news_place_lead` from the last rebuild (step 4 refreshes the list, so tonight's
places come from last night's build), skips any handed off in the last 7 days, searches the website of each place
with no known channel, and for each runs the catalog, Jev's
title screen, captions and Jev's transcript screen as the existing CLIs. No Gemini call is made, and only the Jev
screens cost anything (the cap is `--max-usd`, $1.00 a night, stopping itself). Same VPN rules as step 3: run it after
step 3, skip it if step 3 stopped on exit 5 or `vpn_guard` fails (the step checks `vpn_guard` itself and skips its
YouTube steps), never set `YOUTUBE_REQUIRE_VPN=0`, never retry a block. Skip it with `skip-youtube`. Run it in the
background with a log like the other long steps.

This step never stops the crawl. Read each outcome in `bronze.bronze_news_crawl_lead_run` (today's `run_date`):

- `done`: the steps ran. `no_channel_found`: a `find_channel` place still has no channel or video; nothing to do.
- `stopped_vpn` / `stopped_blocked`: YouTube stopped for the night; say "Surfshark is off" or give the block line.
  The place is tried again tomorrow.
- `stopped_cap`: Jev spend reached `--max-usd`. Report it; don't raise the cap.
- `failed`: a child exited non-zero. Report the place and the line the log shows; open a `bug` issue unless it is
  plainly tonight's network.

Report the places handed off, the videos kept by Jev's title screen, the transcripts fetched, and the Jev calls and
cost the step prints at the end (from `bronze.bronze_llm_call`).

## 3d. Repair reviewed YouTube attribution (#2083)

The catalog loader (step 3, and step 3b's catalog) overwrites each video's government with what the crawl guessed,
which undoes the reviewed wrong-town fixes in the override seed (#526). On December 6, 2026 one catalog run undid about
450 of them. Re-apply them after every catalog run, before any rebuild:

```bash
cd dbt_project && .venv_dbt/bin/dbt run-operation repair_youtube_channel_attribution
cd dbt_project && .venv_dbt/bin/dbt run-operation repair_youtube_channel_attribution --args '{dry_run: false}'
cd dbt_project && .venv_dbt/bin/dbt run-operation repair_youtube_channel_attribution
```

The first dry run says how many rows the catalog moved; the second command repairs them; the last dry run must say 0.
If it doesn't, report the count and stop before step 4. Run only this named operation, never a model build here.
Report the number of rows repaired.

## 3e. Government catalog month counts (#4332)

After the catalog and attribution repair, check that no government channel lost videos in a past calendar month
(Tuscaloosa Jul–Oct 2026 emptied twice while newer months stayed; the 45-day freshness test only watches the newest
video):

```bash
.venv/bin/python -m scrapers.youtube.check_channel_catalog_months --fail
```

It compares `bronze.bronze_event_youtube` month counts to `data/cache/youtube_catalog_month_counts.json` and names
each channel and month that went down. Exit 1: report every drop, open or update a `bug` issue, and still go on with
the rebuild — a drop is a data loss to investigate, not a reason to skip publishing what remains. The first night
only writes the baseline snapshot (no drops). Also run the dbt hole test when step 4's freshness tests run:
`assert_government_channel_catalog_month_holes` (warn) lists mid-catalog zero months.

## 3c. For/against readings of new meetings (v4, #1987)

```bash
.venv/bin/python -m llm.typesafe.screen_propositions \
  --topic homelessness-and-shelters,traffic-safety,parks-funding,bike-lanes,guns,short-term-rentals,pickleball,license-plate-readers,water-fluoridation,data-centers \
  --max-usd 1.00
```

Jev reads each new meeting's agenda items that mention one of these topics against the topic's for/against rules
(design v4, `web_docs/docs/development/jev-topic-positions-design.md` 3.2). It is incremental: a reading already stored
under the same question wording is skipped, so a night reads only the meetings added since. It is paid, and the owner
set the cap at **$1.00 a night** (December 5, 2026): the step refuses when its estimate is over the cap and stops once
the tokens sent reach it. Only LocalView meetings and channels classified as a government's are read; the rest are
counted as skipped, by reason. Run it after steps 3 and 3b (it reads the transcripts they fetched). It doesn't use
YouTube, so it still runs when step 3 stopped for the VPN. Run it in the background with a log.

Read the end of its output:

- the per-topic table: meetings, items, requests, input tokens, cost, and skipped (junk / no channel / undecided / not
  government);
- `Screened N episodes, wrote M rows`: report both, and the Jev cost.
- Stopped at the cap: report it; don't raise the cap. The rest is read tomorrow.
- Stopped at 401, 402, 403 or 429: report the line, and don't retry tonight. Open a `bug` issue only if it isn't plainly
  billing or a rate limit.

This step never stops the crawl.

## 3e. Timed captions for newly quoted videos (#2742)

Only when `vpn_guard` exits 0 and step 3 didn't stop on exit 5, and only while the local API answers on port 8001
(the list comes from it). Skip it with `skip-youtube`. Run it in the background with a log.

```bash
.venv/bin/python -m scrapers.youtube.fetch_quoted_captions --from-api http://localhost:8001 \
  --limit 200 --delay 6 --cookies youtube_cookies.txt
```

It fetches timed captions only for the YouTube videos the state map quotes whose quote has no start time yet, so a
quote plays from where it was said instead of 0:00. Most nights that is a handful; 200 is the most it tries (about an
hour). It never fetches the LocalView backlog: that is out of scope (owner, 2026-12-09). Exit 3 means YouTube blocked
the run: stop, don't retry tonight, and report the block line (usually a stale cookie file). Report the line
`N quoted YouTube videos have no timings; M still to fetch` and the final stats (fetched, no captions, blocked).

This step never stops the crawl.

## 4. Rebuild

Do **not** use `dbt build --select +meeting_browse …`. The leading `+` rebuilds every ancestor, including the 315
models tagged `protected_after_drop` since the November 30, 2026 bronze drop (#1825). Use the `nightly_safe`
selector and the guard instead (`web_docs/docs/development/nightly-rebuild-guard.md`).

```bash
# Fresh manifest so the tag and selector are current
cd dbt_project && .venv_dbt/bin/dbt parse && \
  .venv_dbt/bin/dbt ls --selector nightly_safe --resource-type model --output name > /tmp/nightly_safe_models.txt
cd ..

# Fail (exit 3) if any listed model is protected; exit 2 if the list or manifest is unusable
.venv/bin/python -m hosting.nightly_guard check-selection \
  --manifest dbt_project/target/manifest.json --models-file /tmp/nightly_safe_models.txt

# Gold row counts before the build (local warehouse only; never Neon)
.venv/bin/python -m hosting.nightly_guard counts \
  --manifest dbt_project/target/manifest.json --models-file /tmp/nightly_safe_models.txt \
  --out /tmp/nightly_counts_before.json

cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --selector nightly_safe
cd ..

.venv/bin/python -m hosting.nightly_guard counts \
  --manifest dbt_project/target/manifest.json --models-file /tmp/nightly_safe_models.txt \
  --out /tmp/nightly_counts_after.json
.venv/bin/python -m hosting.nightly_guard compare \
  /tmp/nightly_counts_before.json /tmp/nightly_counts_after.json --max-shrink 0.10
```

If `check-selection` exits 2 or 3, or `compare` exits 4, **stop before publishing** (do not run step 5). Report the
exit code and the printed model or table names. If a model or an error-severity test fails during the build, **stop
before publishing**. Report the failing node and its error line, and open a `bug` issue (AGENTS.md) unless tonight's
data obviously caused it. Warn-severity tests are fine; give their count.

`nightly_safe` rebuilds only unprotected inputs of the seven end models (the ends themselves are protected). The
`tag:serving` build later in this step refreshes the served models tagged `serving`, but not the seven ends or their
protected inputs (#4487; see `web_docs/docs/development/nightly-rebuild-guard.md`). The meeting list is the exception:
the `nightly_meetings` build below moves `meeting_browse`, `event_decision` and the tables under them forward (#4523).

Then the meeting list and the tables under it, by name (#4523). They are tagged `protected_after_drop`, so
`nightly_safe` skips them, and from late November the live meeting list stopped getting new meetings. The
`nightly_meetings` selector rebuilds just these eight, and first `int_event_documents__meta`, the list
`event_documents` finds new transcripts in (#5067). Each of the eight carries a check inside its own transaction: the meeting
list and the two transcript tables roll back if they would lose any meeting or video they already had, other than
ones removed for a recorded reason such as a junk channel (`guard_no_lost_keys`), and `recent_transcribed_meeting` rolls back if it would fall under 80% of its rows
(`guard_no_shrink`). Build it as `nightly_meetings_topic_nightly`, which leaves out three topic tests that dbt pulls in
and that fail until the topic links step below has scanned the new transcripts (#4582), and four
`assert_recorded_meeting_*` tests, which run when `int_recorded_meeting` is built (#5067). Record the list's size and
newest date before and after:

```bash
cd dbt_project
.venv_dbt/bin/dbt show --inline "select count(*) as meetings, max(meeting_date) as newest from {{ ref('meeting_browse') }}" --limit 1
../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --selector nightly_meetings_topic_nightly
.venv_dbt/bin/dbt show --inline "select count(*) as meetings, max(meeting_date) as newest from {{ ref('meeting_browse') }}" --limit 1
cd ..
```

Report both lines (meetings and newest date, before and after). If a guard raises (`guard_no_lost_keys` or
`guard_no_shrink` in the error), **stop before publishing**: the table it names kept its old rows, and the owner
decides whether the removal is real (only then re-run with `--vars '{allow_lost_rows: [<model>]}'` naming the
table, or `--vars '{allow_shrink: true}'`). Any other failure is handled like the rebuild above. Do not add these models to
`nightly_safe`, and do not select their parents: the other inputs are views or protected tables left as they are.

Then the topic links, in this order and in one run (#3050). The selector above doesn't reach them, so until
2026-12-10 they ran only by hand, and the served links fell 897,514 behind the topic tagger. Both are incremental
(#2510): a quiet night scans only the new transcripts. The build runs
`assert_topic_transcript_link_covers_keyword_topic`, which fails if the served links miss any tagged meeting. Since
#4582 the `topic-nightly` timer does this, and the weekly edition, every morning at 5:30 (`python -m hosting.topic_nightly`);
if the last line of `data/cache/topic_nightly/runs.jsonl` is from today with `"status": "ok"`, skip this build. Keep the
batch: without it one run scans every unscanned transcript and spills past `temp_file_limit`:

```bash
cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select int_topic_keyword_hash int_transcript_keyword_topic \
  int_transcript_keyword_scan topic_transcript_link --vars '{keyword_scan_batch: 10000}'
```

A failure here is handled like the rebuild above: stop before publishing, report the node and its error line.

Check the yearly-total and trending-terms guards before publishing (`trending_term` and `trending_term_evidence` are not rebuilt
in the selector above, so if `int_trending_term__candidate` moved ahead of them, they must not be published stale; #1751, #1752):

```bash
cd dbt_project && .venv_dbt/bin/dbt test --select \
  assert_trending_meeting_base_matches_recorded_year \
  assert_trending_term_sensitive_matches_candidate \
  assert_trending_term_evidence_no_speaker_on_sensitive
```

If any fails, **stop before step 5 (Publish to Neon)** until you rebuild `int_trending_term__meeting`,
`int_trending_term__candidate`, `trending_term`, and `trending_term_evidence` together in order (`sync_public_to_neon` includes both tables in
`CIVIC_SERVING` and has no `--exclude` flag, so leaving them out requires an explicit `--only` list without them).

Then rebuild the website matching quality page (#2759). It selects its models by name, so it rebuilds nothing else, and
nothing published reads it: if it fails, report the failing node and go on to publish.

```bash
cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select int_jurisdiction_websites jurisdiction_mapping_analysis \
  jurisdiction_mapping_analysis_sources dq_jurisdiction_mapping_summary dq_jurisdiction_mapping_summary_municipality_places \
  dq_jurisdiction_mapping_summary_by_acs_population_tier dq_jurisdiction_mapping_summary_by_acs_income_level
.venv/bin/python -m ingestion.jurisdictions.mapping.export_quality_json
```

Report the governments with a website for `township` and `municipality` from
`gold.jurisdiction_mapping_analysis WHERE is_government`.

Then rebuild the list of places the news names (#1784). It selects its five models by name, so it rebuilds nothing
else, and nothing published reads them: if it fails, report the failing node and go on to publish.

```bash
cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select stg_news_item int_news_item__place news_item \
  news_item_jurisdiction news_place_lead
```

Report how many places are `find_channel` and `crawl` in `gold.news_place_lead`. Don't start a crawl from the list.

Then rebuild the for/against readings (#1987). Select the models by name: never `stg_jev__…+` or any `+` on the Jev
models (#1956). Their post-hook `guard_no_shrink` rolls back a rebuild that loses more than 20% of rows; if it fires,
report it and don't publish those tables.

```bash
cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select stg_jev__transcript_proposition proposition_meeting_reading \
  proposition_place_summary
```

Report the row counts of `proposition_meeting_reading` and `proposition_place_summary`, and how many places are
`publishable`.

Then rebuild every model the site reads (#2971, owner 2026-12-09: "update what the site depends on after the load").
The selector above builds only the ancestors of seven end models, so most served tables (topic counts, data center
mentions, comments, recorded meetings, votes) were refreshed only by hand. Build them by tag, with no `+`: only the
served models themselves, in dependency order, after the steps above have refreshed their parents. The Jev rules still
hold (#1956): their `guard_no_shrink` post-hook rolls back a rebuild that loses more than 20% of rows.

First rebuild the recorded-meeting catalog by name (#2848). `int_recorded_meeting` isn't a served model, and the
rebuild selector above doesn't reach it, but `recorded_meeting_year` (the share denominator) and `meeting_source_map`
read it: if it is skipped, tonight's shares count yesterday's meetings. A failure here is handled like the rebuild
above: stop before publishing.

```bash
(cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select int_recorded_meeting)
```

Then build the served models and check them:

```bash
cd dbt_project && ../.venv/bin/python -m hosting.dbt_guard --wait-minutes 180 -- build --select tag:serving
cd .. && .venv/bin/python -m hosting.serving_build_check --target-dir dbt_project/target
```

Report the check's line `served models built: N of M`. If any served model failed, **stop before publishing**, report
each `name: status` line, and open a `bug` issue unless tonight's data obviously caused it. A model a `guard_no_shrink`
rollback kept at its old rows counts as failed: report it and don't publish that table.

Then cut start times for the topic quotes whose transcript got timed captions in the last 36 hours (step 3e, step 3
and Open Publica). It only fills empty `start_seconds` on `topic_transcript_link`; it never rebuilds the model:

```bash
cd dbt_project && .venv_dbt/bin/dbt run-operation recut_start_seconds --args '{dry_run: true}'
cd dbt_project && .venv_dbt/bin/dbt run-operation recut_start_seconds
```

Report how many links got a start time. If it fails on a lock, report it and go on: the next night picks them up as
long as the gap is under 36 hours (`--args '{since_hours: 72}'` catches up after a missed night).

Then copy the dbt descriptions onto the rebuilt tables as database comments (#4205, #4240). A rebuild replaces the
tables, which drops their comments. It writes only comments, never data, and builds no model:

```bash
cd dbt_project && .venv_dbt/bin/dbt run-operation apply_column_comments
```

Report its last line (the comments set and skipped). If it fails, report it and go on: it doesn't block publishing.

Then check freshness (see `web_docs/docs/development/data-freshness.md`):

```bash
cd dbt_project && .venv_dbt/bin/dbt source freshness; .venv_dbt/bin/dbt test --select tag:freshness
```

A stale table doesn't block publishing: report each stale source or warning by name, with how old it is. If the same
table was stale last night too, open an `action-item` issue for it.

Last, warm the local API so the first home page load after the rebuild is fast (#3527). It calls the home page's paths
once, one at a time, and lists the slowest; a 404 or a slow path is reported, not a failure:

```bash
python -m hosting.warm_api
```

## 5. Publish to Neon (production stays on Neon; the free tier caps the project at 512 MB)

**Owner gate (#1825).** Do **not** start this step until the owner says to publish in this session (for example
"publish" or "run step 5"). Until the bronze recovery is done, a rebuild that touched gold must not land on Neon
without that word. If they have not said so, stop after step 4, report that publish is waiting on their word, and
leave Neon alone.

Also stop here if step 4's `check-selection` or `compare` failed.

1. `.venv/bin/python -m hosting.neon.sync_event_documents_to_neon --dry-run`. Run the real incremental load (no
   flags) only if the reported size keeps Neon at or under 480 MB; otherwise skip it and report the sizes.
2. `.venv/bin/python -m hosting.neon.sync_public_to_neon --dry-run`. It lists each table's estimated size and the
   total.
3. `.venv/bin/python -m hosting.neon.sync_public_to_neon`. Read the exit code:
   - **4:** the projected size passes 480 MB or the swap's peak passes 512 MB. It stopped before changing anything.
     Don't raise `--max-mb` or force anything. Report the size line and the largest tables, and suggest which table
     to slim or drop from `CIVIC_SERVING`.
   - **1 for one object** (a lock timeout behind a live read): re-run once with `--only <that object>`.
   - **3:** VPN or DNS; see preflight.

Never use `--target dev` unless production is unreachable, and never copy runtime-owned tables.

## 6. Check production

Count the items each of these returns:

- https://www.communityone.com/api/data-centers/sites?state=AL
- https://www.communityone.com/api/data-centers/agenda-items?state=AL&city=Tuscaloosa
- https://www.communityone.com/api/data-centers/job-claims?state=AL
- https://www.communityone.com/api/data-centers/concerns?state=AL&city=Tuscaloosa

Then say whether https://www.communityone.com/data-centers?state=AL&city=Tuscaloosa shows real data.

## Report

A few lines, plain words, full links:

- one line per step: what ran and the counts;
- upcoming meetings found, how many have an agenda, and the places they're in (step 1b);
- news: the GDELT files read and the stories kept, or why it read none;
- YouTube blocks, and what to fix (cookies, VPN, Webshare);
- Gemini cost or the count of videos analyzed;
- the dbt result;
- Neon's size before and after, against the 480 MB budget;
- the production counts.

If the data center pages now show real data, mention that the Erin follow-up draft is ready to send from the
CommunityOne mailbox. Also say that epic #236 can be closed, but don't close it.
