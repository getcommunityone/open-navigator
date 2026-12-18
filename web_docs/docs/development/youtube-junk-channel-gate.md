---
title: YouTube junk-channel gate
description: The one rule that keeps channels flagged as junk or as not a government's out of served meetings, where it is applied, the one-time cleanup of rows already served, and the rebuild steps.
---

# YouTube junk-channel gate

Issue: [#1771](https://github.com/getcommunityone/open-navigator/issues/1771).

## The rule

A channel is **gated** when `bronze.bronze_youtube_channel_classification` flags it positively:
`is_junk is true` or `is_government is false`. A channel with no verdict, or with both flags null, is
**not** gated. We never drop a channel because it has not been scored yet.

The rule is written once, in two dbt views in the `intermediate` schema:

| Model | Grain | Use |
|---|---|---|
| `int_youtube_gated_channel` | one row per gated `channel_id` | the rule itself |
| `int_youtube_gated_video` | one row per `video_id` of a gated channel (from `bronze.bronze_event_youtube`) | anti-join from any mart keyed by `video_id` |

Both are views, not tables. The source is about 1,000 verdict rows, a view is never older than the
verdicts (a table would need a rebuild before every mart that reads it), and `bronze_event_youtube`
has a unique index on `video_id`, so an anti-join is an index probe.

## Where it is applied

- `int_event_youtube__jurisdiction_resolved` and `event_youtube_with_jurisdiction` read
  `int_youtube_gated_channel` (they used to carry their own copy of the rule).
- `event_meeting` leaves out a video in `int_youtube_gated_video`. Every child mart reaches the AI
  analysis through `event_meeting`, so they inherit the gate.
- `event_analysis_provenance` leaves out analyses of gated videos. `event_organization` keeps the
  organization (an entity, not a meeting) and leaves its first/last-seen meeting pointer null when that
  meeting is gated.
- The analyze step already skips `is_junk` channels (`llm.gemini.analyze_backlog`,
  `llm.gemini.browser_policy_analysis`, `llm.enrichment.analysis_load_gate`), but it tests `is_junk`
  only, not `is_government is false`. The promote step
  (`ingestion.youtube.promote_to_c1_event.load_youtube_rows`) has no channel gate.
- The transcript job (`scrapers.youtube.backfill_jurisdiction_transcripts`, the captions step of the batch run)
  leaves out videos of gated channels when it picks a place's videos, before the per-place cap, so a place whose
  only channel is gated gets no caption fetches (#3788: ten Spanish-language personal videos stored under Alicia,
  Arkansas took 9 minutes of a run; gate landed in #3803). `--include-gated-channels` turns it off. A channel with no
  verdict is still fetched, so a wrong channel is stopped only once the classifier (or a reviewer) flags it. To count
  the places in a run whose stored channels are all gated:

  ```sql
  SELECT count(DISTINCT y.jurisdiction_id)
  FROM bronze.bronze_event_youtube y
  WHERE NOT EXISTS (
    SELECT 1 FROM bronze.bronze_event_youtube y2
    WHERE y2.jurisdiction_id = y.jurisdiction_id
      AND NOT EXISTS (SELECT 1 FROM bronze.bronze_youtube_channel_classification c
                      WHERE c.channel_id = y2.channel_id AND (c.is_junk IS TRUE OR c.is_government IS FALSE)));
  ```
- The test `assert_event_meeting_excludes_gated_youtube_channels` fails while any served meeting
  belongs to a gated channel.

## Owner warehouse checks for Alicia and Benson (#3788)

Cloud sessions cannot write local warehouse verdicts. On the owner's machine (`localhost:5433`, database
`open_navigator`), check the channels behind the places named in #3788, seed a gate verdict when a channel is not
the town's, then confirm nothing from that channel is served. **Do not delete bronze** — a verdict is enough for the
transcript job and the served-meeting gate.

Evidence resolved 2026-12-18 (YouTube oEmbed + channel page, User-Agent `open-navigator`):

| Place | `jurisdiction_id` | Channel | `channel_id` | Sample videos |
|---|---|---|---|---|
| Alicia, Arkansas | `alicia_0500700` | Alicia City (`@aliciacity`) — Spanish-language personal/news, not the town | `UCQknS9TsXJFloZwvGQZYZHQ` | `NWmLT56ccrk`, `ceZMQnXvWDE`, `mepKrEjaDK4` |
| Benson, Arizona | `benson_0405770` | Benson alexis (`@Bensonal`) — personal | `UCq7PHkEJTjnsk215RCDuCDA` | `VxKMJD51Ub0` |

Offline fixture mirror: `packages/scrapers/tests/fixtures/youtube_wrong_channels_3788.py`.

**Done on the local warehouse, 2026-12-18.**
- Step 1 confirmed the two channels: Alicia's has 97 stored videos and Benson's has 1.
- Step 2 wrote `manual_seed` verdicts for both, and for a third channel from the same run: Bantam, Connecticut's
  `UCUq70k9GIfKgO34VI-IhmGw`, an orthopedic clinic's channel ("Spine Specialist Litchfield County Ortho").
  - The insert used `ON CONFLICT DO NOTHING`; none of the three had a verdict before.
  - Dickey County, North Dakota's `UCW61-ayRt5r98zsEqgmS0bA` (a Bible-study series) already had a `jev` verdict
    (not a government).
- Step 3: 62 of the 3,954 places with stored YouTube videos have only gated channels.
- Step 4 returns 0 rows. After `meeting_video_jurisdiction` was rebuilt, it holds none of the four channels' videos.
  - One transcript from them is still in `event_documents`, a protected table that isn't rebuilt nightly (#4523).

### 1. Confirm which channel is stored under each place

```sql
SELECT jurisdiction_id, channel_id, count(*) AS videos,
       min(title) AS sample_title
FROM bronze.bronze_event_youtube
WHERE jurisdiction_id IN ('alicia_0500700', 'benson_0405770')
GROUP BY 1, 2
ORDER BY 1, 3 DESC;
```

### 2. Write a seed verdict (no bronze delete)

```sql
INSERT INTO bronze.bronze_youtube_channel_classification AS c (
  channel_id, is_government, is_junk, flag_reason, classification_method, confidence
) VALUES
  ('UCQknS9TsXJFloZwvGQZYZHQ', FALSE, TRUE,
   'manual_seed: #3788 Alicia AR matched @aliciacity Spanish personal/news channel',
   'manual_seed', 1.0),
  ('UCq7PHkEJTjnsk215RCDuCDA', FALSE, TRUE,
   'manual_seed: #3788 Benson AZ matched @Bensonal personal channel',
   'manual_seed', 1.0)
ON CONFLICT (channel_id) DO UPDATE SET
  is_government = EXCLUDED.is_government,
  is_junk = EXCLUDED.is_junk,
  flag_reason = EXCLUDED.flag_reason,
  classification_method = EXCLUDED.classification_method,
  confidence = EXCLUDED.confidence,
  classified_at = now()
WHERE c.classification_method IS DISTINCT FROM 'manual_seed'
   OR c.is_junk IS DISTINCT FROM TRUE
   OR c.is_government IS DISTINCT FROM FALSE;
```

`classification_method` containing `seed` is preserved by `classify_channel_purpose` re-runs.

### 3. Count places whose stored channels are all gated

Run the count query in [Where it is applied](#where-it-is-applied) against the 3,275-place caption list (or the full
`bronze_event_youtube` set) and note the number on #3788.

### 4. Confirm no removed channel is served

```sql
-- Must return 0 rows once the gate views are current and any leftover gold rows are purged.
SELECT m.event_meeting_id, m.video_id, g.channel_id
FROM gold.event_meeting m
JOIN intermediate.int_youtube_gated_video g ON g.video_id = m.video_id
WHERE g.channel_id IN ('UCQknS9TsXJFloZwvGQZYZHQ', 'UCq7PHkEJTjnsk215RCDuCDA');
```

If rows remain, they are append-only leftovers: dry-run then apply
`python -m ingestion.youtube.purge_gated_meetings` (gold only; never bronze). Then refresh the gate views:

```bash
./scripts/dbt.sh run --select int_youtube_gated_channel int_youtube_gated_video
```

## Why a gate is not enough

`event_meeting` is incremental, append-only and `full_refresh=false`, and its child marts keep rows
that are no longer selected. A gate stops new rows. The rows already served stay until they are removed.

## One-time cleanup of rows already served

```bash
# Take a backup first. Dry run (SELECTs only; the session is read-only):
python -m ingestion.youtube.purge_gated_meetings
# Remove the rows, in ONE transaction, children before the parent:
python -m ingestion.youtube.purge_gated_meetings --apply
```

The command is in `packages/ingestion` (`ingestion.youtube`), next to the YouTube promotion code that
creates the meetings. It works on schema `gold` only and never touches `bronze`: the raw analysis
stays. It finds its tables from the catalog:

1. tables with an `event_decision_id`, for the decisions of the gated meetings;
2. every foreign key onto `gold.event_meeting` plus every other table with an `event_meeting_id`;
3. every other base table with a `video_id`;
4. `gold.event_meeting` last.

It refuses a target that is not `localhost` / `127.0.0.1` unless `--target-url-env NAME` names another
environment variable, and it never prints a URL. `--skip-table TABLE` leaves a table alone.

It removes rows instead of refreshing the marts because the bronze inputs of most of them are lossy
since the November 30 bronze drop (see [Bronze schema rebuild plan](bronze-rebuild-plan-2026-11-30.md)),
and a refresh could shrink them.

## After the cleanup

Every model downstream of `event_youtube_with_jurisdiction` or `int_youtube_gated_video` is on the
protected list of the bronze rebuild plan, so no `--full-refresh` is proposed. The steps:

1. Run the cleanup (above), then check: the test's query returns 0 rows.
2. Create the two views and nothing else: `dbt run --select int_youtube_gated_channel int_youtube_gated_video`.
   Two views over about 1,000 and 6,000 rows; no data moves. The on-run hooks run (partition checks,
   indexes, declared foreign keys, republishing the `public` views); they are create-if-missing and
   `create or replace view`, which takes a brief lock on each `public` view.
3. `event_youtube_with_jurisdiction` does not exist as a relation after November 30. Models that read
   it fail until it is created. `dbt run --select event_youtube_with_jurisdiction` creates the view
   (it carries the gate); it is a view, so no rows move.
4. The gate in `event_meeting`, `event_analysis_provenance` and `event_organization` takes effect on
   their next normal (incremental) build. Do not full-refresh them.
5. Check that channel attribution is intact: `dbt run-operation repair_youtube_channel_attribution` in
   its dry-run form must still report 0.

`intermediate.int_event_youtube__jurisdiction_resolved` is a table built before the verdicts and still
holds rows of gated videos. `event_youtube_with_jurisdiction` filters them out, so nothing served
reads them; rebuilding the table clears them.

## Changes from the review (December 4, 2026)

- `events_text_search` (the transcript search table) is gated too. It is rebuilt in full from the transcripts on every run, so without the gate the cleanup's removals there came back on the next build.
- The cleanup runs on one snapshot (`REPEATABLE READ`), so every statement sees the same verdicts even if a crawl writes one mid-run.
- A URL carrying `?host=` or `?hostaddr=` is not trusted as local.
- The data test is a warning, not an error, until the cleanup has run, so a nightly build does not fail on it. Raise it to error afterwards.
- `event_organization` has no rows today. If it has rows by the time the cleanup runs, the command would remove an organization whose first or last meeting is gated rather than clear the pointer; pass `--skip-table event_organization` and say so on #1771.
