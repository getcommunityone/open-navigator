---
title: Nightly rebuild guard
sidebar_label: Nightly rebuild guard
description: Two checks for the nightly dbt rebuild, so it builds no protected model and never publishes a gold table that shrank (#1825).
---

# Nightly rebuild guard

Since the November 30, 2026 bronze drop, most models are **protected**: their bronze inputs are lossy or partial, and a
rebuild can empty or shrink a gold table that is correct now. The list and the reasons are in
[Bronze rebuild plan](bronze-rebuild-plan-2026-11-30.md). The nightly crawl's step 4 used
`dbt build --select +meeting_browse ...`, and a leading `+` rebuilds every ancestor, protected ones included. Step 5
then publishes to Neon. Issue: [#1825](https://github.com/getcommunityone/open-navigator/issues/1825).

`python -m hosting.nightly_guard` (`packages/hosting/src/hosting/nightly_guard.py`) gives step 4 two checks. Neither
writes anything, and neither connects to Neon.

## 1. Does the selection reach a protected model?

```bash
cd dbt_project && dbt parse && cd ..
python -m hosting.nightly_guard check-selection \
  --manifest dbt_project/target/manifest.json \
  --select "+meeting_browse +event_decision +event_meeting_document +job_claim +data_center_site +data_center_agenda_item +area_concern"
```

It reads dbt's `manifest.json` and walks each `+model` upstream, the same way `hosting.nightly_inventory` does
([Nightly build inventory](nightly-build-inventory.md)). It lists every protected model the selection would build.

The protected list is:

- every model tagged `protected_after_drop` (the tag in #1825's contract), plus
- any names in `--protected-file` (one model name per line; a Markdown list item such as ``- `bills` `` also counts).

**An empty list is never called safe.** If no model carries the tag and no file is given, the check exits 2. It does not
pass.

## 2. Did a gold table shrink?

```bash
python -m hosting.nightly_guard counts --manifest dbt_project/target/manifest.json --select "<same selection>" --out before.json
# ... dbt build ...
python -m hosting.nightly_guard counts --manifest dbt_project/target/manifest.json --select "<same selection>" --out after.json
python -m hosting.nightly_guard compare before.json after.json --max-shrink 0.10
```

`counts` takes exact `count(*)` of each selected model that is a table or incremental model in `gold`. It skips views
and other schemas. It reads `LOCAL_DATABASE_URL` (or `OPEN_NAVIGATOR_DATABASE_URL`) only, never a Neon URL.
`compare` fails when a table that had rows lost more than `--max-shrink` (a share; default 0.10, which is 10%) or
disappeared. A table that was empty or missing before can't shrink, and a new table isn't a shrink.

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| 0 | Safe | Go on |
| 2 | The check couldn't run: no manifest, no protected list, an unknown model, or no local database URL | Fix the input. Don't build or publish |
| 3 | The selection builds protected models (they are printed) | Narrow the selection. Don't build |
| 4 | A gold table shrank or disappeared (printed with before and after counts) | Don't publish. Tell the owner |

## The tag and the selector (#1825, held for the owner's merge)

- **Tag.** The 316 protected models carry the dbt tag `protected_after_drop`, set in `dbt_project/dbt_project.yml`
  under each model's folder, one line per model. The list is the one in the
  [Bronze rebuild plan](bronze-rebuild-plan-2026-11-30.md), less the models released since. A test
  (`packages/hosting/tests/test_protected_after_drop_tags_1825.py`) fails if the tags and the plan's list differ. To
  take a model off the list once its bronze inputs are complete, remove its line in both places.
- **Selector.** `dbt build --selector nightly_safe` (`dbt_project/selectors.yml`) is step 4's selection (the ancestors of
  `meeting_browse`, `event_decision`, `event_meeting_document`, `job_claim`, `data_center_site`,
  `data_center_agenda_item` and `area_concern`) minus every tagged model. On 2026-12-16 it reaches 33 of the 86 models
  the old selection built, none of them protected. All seven end models are protected themselves, so the
  selector doesn't rebuild them; it rebuilds only their unprotected inputs.
- With the tag in the manifest, `check-selection` needs no `--protected-file`.

## Wired into `/nightly-crawl` (#1825)

Step 4 of [`.claude/commands/nightly-crawl.md`](https://github.com/getcommunityone/open-navigator/blob/main/.claude/commands/nightly-crawl.md)
lists the `nightly_safe` models (`dbt ls --selector nightly_safe`), runs `check-selection` and `counts` /
`compare` against that list (`--models-file`), then `dbt build --selector nightly_safe`. Step 5 waits for the
owner's word in the session before any Neon sync.

## What a nightly build refreshes, and what it doesn't (#4487)

Checked on 2026-12-18 with `dbt ls` on `main` (nothing built):

| Selection | Models |
| --- | --- |
| Old step 4, `+meeting_browse +event_decision +event_meeting_document +job_claim +data_center_site +data_center_agenda_item +area_concern` | 86 |
| `--selector nightly_safe` | 33 |
| `--select tag:serving` (built later in step 4) | 108 |
| In the old selection, but in neither of the two that run now | 52 |
| Of those, tagged `protected_after_drop` | 52 (all) |

**None of the seven end models is rebuilt on a normal night.** Each is tagged `protected_after_drop`, so `nightly_safe`
leaves it out, and none is tagged `serving`, so the `tag:serving` build doesn't reach it either. This is what the
protection is for: since the 2026-11-30 bronze drop, rebuilding them from lossy bronze could empty or shrink tables that
are right now. The cost is that they stop moving. On 2026-12-18 `public.meeting_browse` held 5,392 meetings, the latest
dated 2026-12-08, while `bronze.bronze_event_youtube` held 6,264 videos published after that date (not all of them
meetings). Until #4523, new meetings and decisions reached these tables only when someone rebuilt them by hand. The
next section is the fix.

**`platform_meeting` is rebuilt every night (#4589, 2026-12-18).** It was protected too, and was last built on 12-12
with 37,889 meetings while the platform readers had saved 398,272, so newly read meetings and their upcoming dates
didn't reach the site. Its one input, `bronze_platform_meeting`, only grows, so it is released from the tag and listed in
`nightly_safe` by name; the row-count guard (`compare --max-shrink 0.10`) still stops a build that shrinks it. A table
swap removes the foreign keys `meeting_body` and `topic_upcoming` hold on it (both protected, so not rebuilt that
night); its post-hook `restore_inbound_foreign_keys` puts them back after the swap.

The other 45 models in the gap are their protected inputs (the `*_from_ai` bronze models, `event_*`, `jurisdictions`,
`item_interestingness`, the LocalView and YouTube attribution models and others):

<details>
<summary>The 52 models no nightly build reaches</summary>

- `area_concern`
- `bronze_decisions_from_ai`
- `bronze_financial_items_from_ai`
- `bronze_meetings_from_ai`
- `bronze_places_from_ai`
- `bronze_public_participation_from_ai`
- `bronze_topics_from_ai`
- `data_center_agenda_item`
- `data_center_site`
- `event`
- `event_decision`
- `event_decision_place`
- `event_documents`
- `event_financial_item`
- `event_meeting`
- `event_meeting_document`
- `event_place`
- `event_place_geocoded`
- `event_topic`
- `events_text_search`
- `int_civic__item_signal_norms`
- `int_civic__item_signals`
- `int_data_center_facility_registry__site`
- `int_decision_topic`
- `int_event_youtube__jurisdiction_resolved`
- `int_events_localview`
- `int_events_localview_enriched`
- `int_jurisdiction_websites`
- `int_localview_jurisdiction_geography`
- `int_meeting_topic_civicsearch`
- `int_policy_question_rollup`
- `int_preferred_event_analysis`
- `int_wikidata__jurisdictions_enriched`
- `int_youtube__attribution_override`
- `item_interestingness`
- `job_claim`
- `jurisdiction_county_crosswalk`
- `jurisdictions`
- `meeting_browse`
- `meeting_question_link`
- `meeting_topic_link`
- `policy_question`
- `question_instance`
- `stg_bronze_event_youtube_transcript`
- `stg_bronze_events_cdp`
- `stg_bronze_platform_meeting`
- `stg_bronze_platform_meeting_caption`
- `stg_data_center_facility_registry`
- `stg_job_claim_ai`
- `stg_platform_meeting_documents`
- `stg_question_instance`
- `stg_wikidata__enrichment`

</details>

To list them again:

```bash
cd dbt_project
dbt ls --select +meeting_browse +event_decision +event_meeting_document +job_claim +data_center_site \
  +data_center_agenda_item +area_concern --resource-type model --output name -q | sort > /tmp/old.txt
dbt ls --selector nightly_safe --resource-type model --output name -q > /tmp/safe.txt
dbt ls --select tag:serving --resource-type model --output name -q > /tmp/serving.txt
comm -23 /tmp/old.txt <(sort -u /tmp/safe.txt /tmp/serving.txt)
```


## The meeting list is rebuilt each night, with a check (#4523)

**Choice (owner, 2026-12-18):** rebuild the meeting list and the tables under it by name each night, with a check that
refuses any night that would drop a meeting already listed. The other two options in #4523 were not picked: making the
list incremental needs new code in a model the site depends on, and untagging the models would also open them to every
other selection.

**What runs:** `/nightly-crawl` step 4 builds `--selector nightly_meetings` after `nightly_safe`. The selector names
`int_event_documents__meta` (the list `event_documents` finds new transcripts in, #5067) and these nine models one by one,
with no parents:

| Model | Check |
| --- | --- |
| `events_text_search`, `event_documents` | `guard_no_lost_keys('video_id', snapshot=true)`: no transcript it had may go, unless its bronze transcript row still exists (excluded, tombstoned, text changed, place out of scope), its channel is gated as junk, or (for `event_documents`) it is an Open Publica transcript (`openpublica:<meeting_id>`) whose YouTube recording now has an eligible, ungated transcript (>=100 bytes, not `excluded:` or `tombstone:`) in `bronze_event_youtube_transcript` (#5404) |
| `meeting_browse` | `guard_no_lost_keys('event_meeting_id')`: no meeting it had may go, unless its transcript left `event_documents` |
| `recent_transcribed_meeting` | `guard_no_shrink()`: rows leave on purpose (age, or analysis done), so only the 80% floor |
| `event_meeting_jurisdiction` | `guard_no_shrink()`. Built here, after `event_meeting`, so a meeting added that night gets its government (#5470) |
| `bronze_meetings_from_ai`, `bronze_decisions_from_ai`, `event_meeting`, `event_decision` | none needed: incremental appends; `trim_to_best_model` never empties a meeting |

**How the check works:** the hooks run inside the model's own transaction (`dbt_project/macros/guard_no_lost_keys.sql`).
For a table model the old keys are read from `<name>__dbt_backup`; for an incremental model a pre-hook copies them into a
temp table dropped at commit, and the check raises if that copy is missing (the transaction ended early). Keys that left
for a recorded reason pass and are counted in a notice; the reasons are the ones the sync hooks already remove rows for.
What the guard stops is a transcript whose bronze row is gone, the loss the 2026-11-30 drop caused. If any other old key
is missing after the model's own sync hook, the hook raises, the transaction rolls back, the table keeps its old rows,
and the night stops before publishing. A deliberate removal, on the owner's word:
`--vars '{allow_lost_rows: [event_documents]}'` for the models named, or `true` for all of them.

**What it does not do:** a meeting reaches `meeting_browse` only once it has an AI analysis and a transcript; newer
transcribed meetings without analysis show in `recent_transcribed_meeting`. The live site changes only after step 5,
which still waits for the owner to say "publish".

## Topics are tagged each morning (#4582)

**Choice (owner, 2026-12-18, option 1 on #4582):** take the incremental topic models off `protected_after_drop` and build
a named list each morning, from a timer. The topic scan had last run by hand, so the week of 2026-12-07's editions went
out with no topics. The other options were a `+` walk with a row-count check (80 models, 33 of them protected), or
waiting for #4523.

**Released:** `int_transcript_keyword_topic`, `int_transcript_keyword_scan` and `topic_transcript_link`. They are
incremental (delete+insert or merge on their keys), so a run never swaps the whole table. Their sync hooks remove rows
only for the reasons they list: a transcript that left `event_documents` or was fetched again, a recording that isn't a
public meeting, a topic whose phrases changed, or a link no longer in `int_transcript_keyword_topic`. This differs from
#4523's reasoning ("untagging would open them to every other selection"): a rebuild of these three can't drop the rows
the 2026-11-30 drop protected against, so being in other selections costs little. They stay out of `nightly_safe`,
which runs before `event_documents` moves.

**Lag evidence (2026-12-21, #3355):** City of Northport, AL kept loading captioned meetings through 2026-11-16, but
`topic_transcript_link` for that place still stopped at 2026-05-18 because `int_transcript_keyword_topic` had not scanned
those transcripts yet. Same pattern on dozens of other Alabama places. Details:
[Northport meetings after May 2026](northport-meetings-after-may-3355.md).

**What runs:** `topic-nightly.timer` at 5:30 a.m. Central starts `python -m hosting.topic_nightly`
(`packages/hosting/src/hosting/topic_nightly.py`):

1. `dbt parse` into `target/topic_nightly`; the run stops if any listed model is tagged `protected_after_drop` again.
2. Row counts of the listed tables (gold and intermediate). If they can't be counted (no database URL, the database
   down), the run fails before building anything.
3. `dbt build --selector nightly_meetings_topic_nightly`: the #4523 build above, with its guards, so the night's
   transcripts are in `event_documents`. The selector is `nightly_meetings` without twelve tests that dbt's eager
   test selection pulls in: three check the scan against the transcripts, four check `int_recorded_meeting` (#5067),
   one reads `meeting_video_jurisdiction` (#5155), one checks the quotes `topic_transcript_link` cleans (#5193) and
   three read the clips and the data center tables (#6006). The next step builds those tables and runs the tests.
   It also builds `int_not_a_meeting_recording` before `recent_transcribed_meeting`, so a recap posted that day isn't
   listed as a meeting (#6006).
4. `dbt build --select` the named list in `NIGHTLY_MODELS`, with `--vars '{keyword_scan_batch: 10000}'`: the three
   released models, the edition's meeting list (`student_event_video`,
   `int_event_youtube__jurisdiction_resolved` (#5735), `int_recorded_meeting`, `meeting_source_map`), the counts the maps and shares read (`topic_meeting`,
   `meeting_video_jurisdiction` (#5155), `topic_meeting_year`, `recorded_meeting_year`, `recorded_meeting_county`,
   `topic_outcome_count`; #5103), the weekly edition models and `str_alliance` (#5127). `weekly_edition` appends only a finished week, so Monday's run adds last
   week with its topics. The on-run-end hook republishes the local `public` views. Two tests are
   left out, because each compares the counts with a table this job doesn't rebuild:
   `assert_trending_meeting_base_matches_recorded_year` (the trending terms are
   [rebuilt by hand](trending-terms-and-hot-words.md)) and `assert_topic_meeting_lean_within_topic_meeting_year` (that
   table is still protected).
5. Row counts again. A table that lost more than 10% of its rows fails the run. The live week,
   `weekly_edition_live_item`, is counted but not checked: it starts nearly empty every Monday.
6. Moves the local API's data version (`hosting.warm_api`).

The first dbt call goes through `hosting.dbt_guard` with no wait: when another build holds the lock at 5:30, the morning
is skipped. The topics call waits up to an hour, because the meeting half has already run; still busy after that is a
failure. It names no dbt target, so it never builds Neon or Lakebase. A failure, or a stop by systemd at its 4-hour
limit, writes the run's line in `data/cache/topic_nightly/runs.jsonl` and then sends one job alert (step and time only).

**A database restart gets one second try (#5883).** On 31 December 2026 Ubuntu's automatic update restarted PostgreSQL in
the middle of the meetings step, and the night ended there. The job now asks the database when it last started, before
each dbt step and again when one fails. If it restarted, or doesn't answer, the job waits up to 10 minutes for it and runs
that step once more; `retried` in the runs file names the step. A second failure, or any other failure, stops the run and
sends the alert as before. The second try counts toward the unit's 4-hour limit.

Two changes made the nightly build possible (#4582):

- **Cleaned transcripts are scanned again (#5193).** The scan log keeps each transcript's length. When a clean-up
  changes the text, the length no longer matches and the next batches scan that transcript again; nobody has to remove
  log rows. The 6,961 LocalView transcripts scanned before their caption stamps were gone (24 December 2026) have no
  length on record, so they are scanned again the same way.
- **The scan-coverage test warns while batching.** `assert_keyword_scan_covers_every_transcript` fails when any
  transcript is missing from the scan log. With `keyword_scan_batch` set, a run covers part of the backlog by design, so
  the test is a warning; a full run without a batch keeps the error.
- **An outdated link goes with the speaker rows on it (#4667, owner's yes of 2026-12-23).** `topic_link_sync` removes
  links no longer in `int_transcript_keyword_topic`. `meeting_passage_speaker` isn't rebuilt nightly and holds a foreign
  key to them, so the hook first removes its rows on those links, and those recordings' `meeting_passage_speaker_scan`
  rows. The next speaker build reads the recordings again and brings back every passage that still holds. On 2026-12-23
  that was 11 of 115,186 speaker rows. If more than 1,000 rows and more than 5% of the table would go, the hook removes
  no speaker row and keeps their links, and the test `assert_no_outdated_topic_link` warns: check the keyword scan first.

Two failures in the run of 2026-12-23 led to two more (#5127):

- **The weekly edition's lines stay under the 5 GB temporary-file limit.** Adding the week of 2026-12-14 to
  `weekly_edition_item` ran for 1,180 seconds and then hit `temp_file_limit`: Postgres paired every place with every
  recent record before keeping each place's own. The model now joins each place to its own governments first, in
  materialized steps. The same select took 23 seconds, with identical rows for the 34 places compared.
- **`str_alliance` is rebuilt after the links it counts.** Its test compares its short-term rental counts with
  `topic_transcript_link`, so rebuilding only the links failed the run.

**Topic edits are applied by hand.** The timer doesn't rebuild `int_topic_phrase` or `int_topic_keyword_hash`. An edit
to a topic's phrases removes that topic's links on every transcript, and a batched run scans only part of them, so the
links would be missing until the batches reached every transcript, for weeks while the backlog lasts. Apply an edit
after the backlog is logged (about 2027-01-22): then every transcript is in the scan log, and one run of those two
tables and the three released models, through `hosting.dbt_guard`, re-scans the edited topic on all of them.

**The counts are rebuilt each morning (#5103).** No scheduled job refreshed them before, so on 2026-12-23 the data
center map showed 7,685 meetings when the record held 9,590, and Alabama showed 73 instead of 96. The owner took
`topic_meeting_year` and `recorded_meeting_year` off `protected_after_drop` that day: their inputs, the topic links and
the meeting list, are rebuilt every morning, so holding them back only left the maps behind the record. A rebuild that
day took `topic_meeting_year` from 458,432 to 476,972 rows. The five tables took about 5 minutes.

**Counts per government come from `topic_meeting` (#5155).** `topic_place_meeting` is still protected, so no scheduled job
rebuilds it. On 2026-12-23, 29,981 of its 88,788 (topic, government) counts differed from the record, and it held 851,151
placed meetings against 905,290. Of the two fixes on #5155 (release the table, or count in the API), the API was chosen:
the question maps' `meetings_found` (`_FOUND_PLACES` in `api/routes/topic_question_readings.py`) counts `topic_meeting`
by the government `meeting_video_jurisdiction` gives each meeting. The job now rebuilds that small table too (about 15
seconds). The story county map already counted from `topic_meeting_year`. `topic_place_meeting` still supplies the older
AI readings and settles which of two same-named places is meant; its `meetings` column is used only when
`topic_meeting_year` can't be read or has no rows for the topic. Where meetings were read, the larger of
`topic_place_reading.meetings_discussed` and the live count is shown, so a place never shows more meetings read than
found.

**Batch, measured:** on 2026-12-18, 345,200 transcripts were not in the scan log, and 309,325 of them already had topics
from the scan before the log existed; about 35,900 had none. PR #4627 timed a batch of 20,000 at 102 minutes on a busy
machine, so the default of 10,000 a morning is about 50 minutes for the scan. Newest first, the night's new transcripts
are always in the first batch; the whole backlog is logged after about 35 mornings, near 2027-01-22. It is local work
and costs nothing. Each run's minutes are in the runs file; if a run nears the 4-hour limit, lower `--batch`.

**What it does not do:** an edition already published keeps what it had, so the week of 2026-12-07 stays without
topics. `topic_upcoming`, `item_interestingness` and the other protected tables the edition reads are not rebuilt here.

## `event_place_geocoded` released for nightly rebuild (#5986)

On 2026-12-31 the owner released `event_place_geocoded` from `protected_after_drop` so it can be materialized as an
indexed table (`(latitude, longitude)`, `(place_id, analysis_id)`, `(event_place_id, extracted_at)`), avoiding full
partition scans over `gold.event_place` on `POST /api/near-home` latitude/longitude lookups.
`llm.mentions.referenced.nightly` rebuilds it first in `HOME_MODELS`, right before `stg_places__home_address` and
`event_place_home`, so new `bronze.place_geocode_cache` entries appear nightly.

## Still to do (#1825)

- A fresh backup of gold and intermediate, streamed to Drive, before a rebuild that touches them (owner / laptop).
