---
title: Incremental nightly build
description: How the nightly dbt build processes only what changed, starting with event_documents, and the rules every incremental model follows.
---

# Incremental nightly build

Issues [#2341](https://github.com/getcommunityone/open-navigator/issues/2341) (the whole nightly build) and
[#1496](https://github.com/getcommunityone/open-navigator/issues/1496) (`event_documents`, the first model).

## Why

Every model in the nightly build was a full `table` rebuild, even when almost nothing changed. `event_documents`,
the transcript corpus behind search, the topic links and the maps, took 66 minutes at 131,000 rows and 80 minutes at
139,000. With Open Publica (#2284) it grows past 160,000 rows, heading for about 200,000. Its 66 downstream models
were rebuilt in full behind it. While it ran it held locks that stalled the loaders: on December 7 the Open Publica
download waited on it.

The owner's rule (December 7, 2026): the nightly build uses change data capture and incremental updates.

## The pattern

Each incremental model is split in two:

1. **Membership and metadata.** A cheap model says which rows belong and what their metadata is, without the
   expensive columns (text, `to_tsvector`) or indexes. For `event_documents` that is the view
   `int_event_documents__source`, and the table `int_event_documents__meta` (the same rows without the text),
   built once per run.
2. **The expensive model** is dbt `incremental` with a `unique_key` and `delete+insert`. On an incremental run it
   reads only:
   - rows whose key isn't in the target yet;
   - rows whose change column is newer than the target's high-water mark. For transcripts the change column is
     `created_at`, the time the transcript was fetched.

A post-hook then keeps the target equal to what a full rebuild would produce, without touching the expensive
columns:

- **Removals:** rows whose key left the membership model (a junk-gated channel, a non-US meeting, a removed
  transcript) are removed.
- **Metadata:** columns that come from other models (the meeting link `event_id`, title, date, place) are updated
  where they differ.
- **Foreign keys:** when a parent table is rebuilt, dbt drops its old copy with `CASCADE`, which drops our foreign
  key to it. The hook adds it back if it is missing.

**LocalView fallback (#2507).** A transcript's title, date and place come from the golden event, then the YouTube
catalog (`event_youtube_with_jurisdiction`), then LocalView's own record (`bronze.bronze_events_localview`). The LocalView
v27 load (#2500) added about 166,000 meetings the YouTube catalog doesn't hold, and this is how they get a state and
city. Because the sync hook refreshes metadata from `int_event_documents__meta`, older transcripts that were missing a
place pick it up on the next run too.

## events_text_search (#2512)

`events_text_search` (the best transcript per video, linked to its meeting) was a 49-minute nightly rebuild and a 12 GB
table. It is now incremental: `delete+insert` on `video_id`, reading only bronze transcripts whose
`coalesce(last_updated, created_at)` is newer than the table's `source_updated_at`.

The staging view under it trims every transcript's full text, so making it a plain view was tried and rejected: every
read would scan about 12 GB of text. The incremental predicate is evaluated first, so the full-text checks only run on
new and updated rows.

`events_text_search_sync()` removes rows whose transcript is gone, now excluded or tombstoned, gated as junk, or
changed without being re-inserted. It also re-links `event_id` through `int_event_video_keys`, because the event mart is
renumbered on every build. `--vars '{full_run: true}'` reads every transcript again, with no table swap.

**First switch-over:** the table built before #2512 has no `source_updated_at`. Add it and fill it from bronze once:

```sql
alter table gold.events_text_search add column if not exists source_updated_at timestamp;
update gold.events_text_search e
  set source_updated_at = coalesce(b.last_updated, b.created_at)
  from bronze.bronze_event_youtube_transcript b
  where trim(b.video_id) = e.video_id;
```

**Unchanged re-fetches are skipped (#2584).** Fetch time only picks the candidates. A transcript we already hold is
rewritten only when an md5 fingerprint of its text differs from the stored one. Open Publica's second pass re-stamps
every transcript it re-reads; on 8 December 2026 that made 15,816 unchanged transcripts look new and cost 40+ minutes
of rewriting and re-indexing. An unchanged row keeps its `created_at`, so the topic links don't re-scan it either.

**The text compare runs on candidates only (#3666).** The candidate ids, then their source rows, are built first in
`MATERIALIZED` CTEs, and only those rows are compared with the stored text. Before this, the planner ran the md5 compare
on every held transcript (about 356,000) before it joined them to the candidates, reading both texts out of TOAST for
each. The byte lengths are compared before the md5: they come from the TOAST header without reading the text, and a
different length means different text.

**ANALYZE runs only after a big change (#3666).** `event_documents` ends with an ANALYZE so the models built after it in
the same run are planned on fresh statistics (#533). It takes 6 to 17 minutes, because the expression index on
`to_tsvector('english', content)` makes ANALYZE convert all 30,000 sampled transcripts again. The post-hook
(`macros/event_documents_analyze.sql`) now runs it only:

- on a full refresh, with `--vars '{full_run: true}'`, or with `--vars '{event_documents_analyze: true}'`;
- on a table that was never analyzed;
- when the rows changed since the last analyze (`pg_stat_user_tables.n_mod_since_analyze`) are more than 10% of the
  table, the same threshold autoanalyze uses.

On a quiet night it is skipped, and autoanalyze catches up on its own schedule. The STATISTICS target of the expression
index is left as it is: lowering it would make every ANALYZE cheap, but the API's full-text search plans have to be
checked first.

**More than about 20% changed: ask the owner for a full refresh.** When a load adds or re-reads more than about 20% of
`event_documents` (about 70,000 of 356,000 rows today), the incremental path rewrites that many rows one delete and
insert at a time through three GIN indexes, which can cost more than building the table again (158,467 rows took
140 minutes incrementally). Stop and ask the owner to run
dbt's full-refresh flag on the named model only (`dbt build --select event_documents` with that flag). The owner runs
it, since the destructive-operation guard keeps agents from starting it. The first full refresh also renumbers the
roughly 135,000 rows that still carry pre-#1496 `event_document_id` values; check any table that holds
`event_document_id` first (today only `meeting_digest`, which is empty).

**Build `int_event_documents__meta` in the same run (#5067).** `event_documents` finds new transcripts and refreshes
places, titles and dates from this table, not from the source view. A selection that names `event_documents` without it
reads the last build's list: new transcripts don't arrive and a reviewed place stays wrong. `nightly_meetings` left it
out until 2026-12-21, when 471 transcripts still showed the place a review had moved them away from. By hand, build
`int_event_documents__meta event_documents`.

## Quote start times (#2547)

`topic_transcript_link.start_seconds` is the second in the recording where the topic first comes up. It is the start of
the first timed caption that holds one of the topic's keywords; a phrase split across two captions is found by joining
each caption with the next. The map card, the topic meeting lists and the story pages start the video there. Only
transcripts with timed captions have it: YouTube-fetched and Granicus transcripts (about 51,000). LocalView and Open
Publica transcripts have no timings in `event_documents`, so their quotes play from the start; nothing is guessed.

**Switch-over:** the column is part of the served contract (`on_schema_change: fail`). Before the next incremental run,
add it and fill it for links already in the table (new links get it from the model):

```sql
alter table gold.topic_transcript_link add column if not exists start_seconds numeric;
-- then backfill links whose transcript has timed captions (run once; see the model for the matching rule)
```

The backfill uses the same rule as the model, with `kw_regex` built from the topic's curated keywords.

## Rules for every incremental model

- **Stable keys.** No `ROW_NUMBER()` over the whole table as a key, because an incremental row would get a number
  that clashes or shifts. `event_document_id` is now a 60-bit hash of `video_id` (#1496, #1974). Rows built before
  the change keep their old number until the next full rebuild. That's harmless, because consumers only join on it
  within a build.
- **Junk gate is direct, not a proxy (#1974).** `int_event_documents__source` excludes junk via
  `int_youtube_gated_video` (same as `events_text_search`). It must not treat “absent from
  `event_youtube_with_jurisdiction`” as junk: that view can drop a real meeting for other reasons
  (legacy `jurisdiction_id` joins before #2924), and the proxy then deletes the transcript on rebuild.
- **Heal missing ETS rows (#1974).** `events_text_search_sync` can delete a row while its channel is gated. When
  the gate lifts without a bronze timestamp bump, the watermark alone never re-inserts it, and the next
  `event_documents` rebuild drops it. Incremental `events_text_search` also re-reads eligible staging rows that are
  missing from the table, so membership catches up without `--vars '{full_run: true}'`.
- **A change column at the source.** Every bronze table an incremental model reads has a timestamp set on insert
  and on update by its loader. A table without one can't be read incrementally, and #2341 lists those tables.
- **Volatile parents are re-linked every run.** `event.event_id` is renumbered on every build, so the hook
  refreshes `event_id` each run. It touches only rows whose value changed.
- **A full rebuild is the safety net:** weekly, after a change to the exclusion rules, or when a contract changes.
  The owner runs it. The destructive-operation guard keeps agents from starting one.
- **Same contract.** The served columns, keys and indexes don't change. `public` views stay the same shape.

## What a night costs

Measured December 7, 2026 against the local warehouse, while a GIN index build was competing for disk:

- Evaluating the full membership (163,527 transcripts) took 6 minutes. That is now done once per run, into
  `int_event_documents__meta`.
- Of those, 28,125 were new since the last build. Only those would be read, converted to `to_tsvector` and
  indexed. The other 135,000 are left alone.

Measured end to end on the local warehouse, December 7, 2026:

| Run | Rows added | Time |
|---|---|---|
| Full rebuild (`table`, before #1496) | all 163,527 | about 3 h (2 h 46 min before index builds finished) |
| Incremental run 1: the backlog (13,600 YouTube transcripts missed by a stale `events_text_search`, plus new Open Publica transcripts) | 33,624 | 52 min, plus 3 min for `int_event_documents__meta` |
| Incremental run 2: a normal night (what the Open Publica download added meanwhile) | 2,564 | 14 min, plus 2½ min for `int_event_documents__meta` |

After run 2 the table held 199,700 rows, exactly the rows of `int_event_documents__meta`, with no duplicate
`video_id`. The FK to `event` was in place, and every test passed, including
`assert_event_documents_covers_captioned_transcripts`, which had warned about the 13,600 missing transcripts.

Most of a quiet night's 14 minutes is fixed cost (the anti-join against the source view and the sync hook), not the
new rows. That is the next thing to trim. The before-and-after nightly times are recorded on #2341.

## The topic links (#2510)

`int_transcript_keyword_topic` (which transcripts mention which topic) and `topic_transcript_link` (each link with a
highlighted quote) are incremental too.

- **What an incremental run scans:**
  - every transcript the video scan log doesn't hold (`intermediate.int_transcript_keyword_scan`, below), against every
    topic. Until #2620 it scanned the transcripts whose `event_documents.created_at` was newer than the highest
    `doc_created_at` already tagged, so a backfill with an older `created_at` was never scanned;
  - every transcript, for any topic whose fingerprint in `int_topic_keyword_hash` changed. The fingerprint is an md5 of
    the topic's phrases and its minimum phrase hits (`curated_topic_link_rule`), so editing one topic's keywords
    re-scans only that topic.
  - A topic counts as changed when its fingerprint differs from the one recorded in
    `intermediate.int_transcript_keyword_topic_scan` (one row per topic: `topic_id`, `topic_keyword_hash`,
    `scanned_at`). The model's pre-hook creates that table if it is missing, and `keyword_topic_sync()` records every
    topic's fingerprint after each run. Until #2660 a topic whose phrases matched no transcript left no rows, so it
    looked changed on every run and re-scanned every transcript (39 topics on 8 December 2026).
  - The two scans are separate legs of one `union all`, not an OR'd join, so Postgres plans each on its own.
- **The video scan log (#2620).** `int_transcript_keyword_scan` has one row per `(video_id, topic_keyword_hash)`, with
  that pair as its primary key, plus `doc_created_at` (the transcript's `created_at` when scanned) and `scanned_at`.
  `topic_keyword_hash` there is an md5 of every topic's hash at scan time, the vocabulary the video was scanned against
  (a topic added or edited later is re-scanned by the per-topic log above, not by logging every video again). A
  transcript is unscanned when the log has no row for its `video_id` at its current `created_at`, so a backfill with
  any `created_at` is picked up, and a re-fetched transcript (newer `created_at`) is scanned again. It also keeps
  `content_length`, the transcript's length when scanned (#5193): text cleaned in place keeps its `created_at`, so a
  different length, or none on record, sends the video back for one more scan. The topic table
  can't be the log: a video that matched no topic has no row there and would be scanned on every run, which is why the
  log is its own model, written right after `int_transcript_keyword_topic` (it depends on it, so a failed topic run
  logs nothing and the next run scans the same videos). Build both in one run. The topic model's pre-hook creates the
  empty log if it is missing, and the log's post-hook adds the primary key and drops videos that left `event_documents`.
- **Scanning in batches (#4582).** The first run after the log came in has to scan every transcript, about 295,000,
  and on the local warehouse that spilled past `temp_file_limit` (5 GB) after 32 minutes on 2026-12-18.
  `--vars '{keyword_scan_batch: 20000}'` limits a run to that many unscanned videos, newest transcript first, so the
  latest meetings get their topics first. Both models take the batch from the same macro (`keyword_scan_batch`) in the
  same run, before the log changes, so they pick the same videos. Run
  `dbt run --select int_transcript_keyword_topic int_transcript_keyword_scan --vars '{keyword_scan_batch: 20000}'` until
  a run scans nothing, then build the models downstream once. On 2026-12-18, with the machine under heavy load, a batch
  of 20,000 took 102 minutes and wrote 153,381 links.
  - On a warehouse where the log doesn't exist yet, the log model's first run fails with "relation already exists":
    dbt decided it was a new table before the topic model's pre-hook created it. Run the log model again on its own,
    with the same batch, before anything adds a transcript; it then logs the same videos.
  The first incremental run after #2620 finds an empty log and scans every transcript once, the same work as a full
  re-scan; that rebuild is the owner's to start. Two tests watch it: `assert_keyword_scan_covers_every_transcript` fails
  when a transcript has no log row after the build, and `assert_keyword_topic_covers_every_source_year` fails when a
  source (`document_source`) has 20 or more public placed transcripts in a year and none of them has a topic row.
  In a batched run only scanned transcripts count toward the 20 (#6004): on 2027-01-01 the topic nightly stopped on 21
  archive.org transcripts from 2012, of which 18 were still waiting for their batch.
- **`keyword_topic_sync()`** then removes links a full rebuild wouldn't produce: the transcript left search or is a
  non-public recording, the topic's fingerprint is old, or the transcript was re-fetched. It also refreshes the place.
- **`topic_transcript_link`** cuts quotes only for links new to it, or re-scanned by the latest topic-matching run
  (`_scanned_at`). `topic_link_sync()` removes links that left and refreshes place and hit counts. Build it after
  `int_transcript_keyword_topic` in the same run.
  Most of its time goes on finding the caption where the topic first comes up. On 21 December 2026 that step ran past the
  60-minute limit on a catch-up of about 77,000 links and failed. It now stops at the first caption that matches (#1495),
  and the limit is 3 hours. `--vars '{full_run: true, statement_timeout: 20h}'` cuts all 1.76 million again: about 14 hours.
- **Place must match the keyword table (#3462, 2026-12-13).** 3,472 links (852 meetings) kept a stale place, so
  Alabama counted 135 meetings from Indiana, Michigan, Georgia and Tennessee counties with the same names. The
  incremental strategy is now `merge`, which updates a link in place: the old `delete+insert` deleted rows that
  `meeting_passage_speaker` still referenced, and the foreign key stopped the run. The test
  `assert_topic_link_place_matches_keyword_topic` (severity error) fails when any link's state or place differs from
  `int_transcript_keyword_topic` or from `event_documents` after applying reviewed state overrides in
  `int_transcript_place_correction` (#5237, #5335). The keyword table refreshes its place from `event_documents`
  only when it is built (`keyword_topic_sync()`), so build it before `topic_transcript_link`: on 13 December 33,291 of
  its rows (5,680 meetings, among them Carroll County, Maryland, filed under Mississippi) were stale.
- **The nightly build runs both (#3050, 2026-12-10).** The nightly selector (`+meeting_browse …`) doesn't reach either
  model, so they had run only by hand: the tagger re-scanned every topic on 8 December, `topic_transcript_link` was last
  built on 7 December, and 897,514 curated links (3,679 for data centers, including Birmingham's ordinance meetings)
  were tagged but never served. `nightly-crawl` now builds `int_topic_keyword_hash int_transcript_keyword_topic
  int_transcript_keyword_scan topic_transcript_link` as its own step, and `assert_topic_transcript_link_covers_keyword_topic` fails when any
  curated link is tagged but not served. The topic counts built from the links (`topic_meeting_year`,
  `topic_place_meeting`, `browse_*_transcript_count`) are still rebuilt by hand with the topic chain.

### The full-run flag

`--vars '{full_run: true}'` makes these models (and `event_documents`) re-process every row through the incremental
path. It uses inserts and deletes only, with no table swap, so readers are never locked out. dbt's own full-refresh flag
still drops and rebuilds a model from scratch; the owner runs that one, since the destructive-operation guard keeps
agents from starting it.

### First switch-over

The tables built before #2510 lack `topic_keyword_hash`, `doc_created_at` and `_scanned_at`. Add them and fill them
from current data once, so the first incremental run doesn't treat every topic as changed:

```sql
alter table intermediate.int_transcript_keyword_topic
  add column if not exists topic_keyword_hash text,
  add column if not exists doc_created_at timestamp,
  add column if not exists _scanned_at timestamptz;
update intermediate.int_transcript_keyword_topic t
  set topic_keyword_hash = h.topic_keyword_hash, doc_created_at = d.created_at, _scanned_at = now()
  from intermediate.int_topic_keyword_hash h, gold.event_documents d
  where h.topic_id = t.topic_id and d.video_id = t.video_id;
```

Build `int_topic_keyword_hash` first, with the same phrases the table was built with.

## Locks (#2345)

Owner, December 7, 2026: "can the other service read without a lock ... look for opportunities to optimize performance
with no lock." Every read in Postgres takes a lock, but the weakest one, and it conflicts only with ACCESS EXCLUSIVE.
So the question is which of our writes take a lock that stops readers, and for how long.

| Operation (where we do it) | Lock it takes | What it blocks |
|---|---|---|
| `SELECT` (the API, dbt reading a source) | ACCESS SHARE | Only ACCESS EXCLUSIVE. Never another read or a row write. |
| `INSERT`, `UPDATE`, `DELETE` (loaders, incremental `delete+insert`, the sync post-hooks) | ROW EXCLUSIVE | Plain `CREATE INDEX`, adding a foreign key, and ACCESS EXCLUSIVE. Not reads. |
| `VACUUM`, `ANALYZE`, `CREATE INDEX CONCURRENTLY` | SHARE UPDATE EXCLUSIVE | Other DDL and other vacuums on the table. Not reads or writes. |
| `CREATE INDEX` without `CONCURRENTLY` (an index added by hand outside a build) | SHARE | Row writes until it finishes. Not reads. |
| `CREATE TABLE ... REFERENCES parent` (a contract foreign key on a `__dbt_tmp` build), `ALTER TABLE ... ADD FOREIGN KEY` | SHARE ROW EXCLUSIVE **on the parent**, for the whole transaction | Row writes on the parent, and any DDL on it (a parent's swap, its backup's removal). Not reads. |
| `REFRESH MATERIALIZED VIEW CONCURRENTLY` | EXCLUSIVE | Row writes. Not reads. |
| `ALTER TABLE ... RENAME` (dbt's `table` swap), `ALTER TABLE ... ADD COLUMN` (even `IF NOT EXISTS` when the column is there), `DROP TABLE` (dbt removing `__dbt_backup`), `TRUNCATE`, plain `REFRESH MATERIALIZED VIEW`, `CREATE OR REPLACE VIEW` (on the view) | ACCESS EXCLUSIVE | **Everything, reads included.** |

**The queue rule.** A lock request that has to wait also blocks every later request that conflicts with it. One
ACCESS EXCLUSIVE request waiting behind a long build holds up every new reader behind it, even though the build itself
never blocked them. That is how the API's topic endpoints hung for 2½ hours on December 7: a backup removal waited on a
foreign-key build, and every read of the topic tables queued behind the removal.

What we do about each:

- **Incremental models instead of swaps** (the pattern above). A run takes ROW EXCLUSIVE, which never blocks a reader.
  This is the main fix.
- **The swaps that remain wait at most `swap_guard`'s `lock_timeout` (10 s) per attempt and retry** for about 30
  minutes (`postgres__rename_relation`, `dbt_project/macros/swap_guard.sql`), so a long reader delays a swap instead
  of discarding a finished build. See [Non-blocking table rebuilds](./non-blocking-table-rebuilds.md).
- **Backup removal is done (#2396).** The removal of `__dbt_backup` waits at most 5 s per attempt, then renames the
  backup aside instead of waiting.
- **Loader helper (#2345).** `core_lib.db.lock_safe` has `ensure_columns` and `ensure_index`. Both read the catalog
  first and run no DDL (so take no lock) when nothing is missing; otherwise they use a 5 s `lock_timeout` with retries,
  and indexes are built `CREATE INDEX CONCURRENTLY`. `llm.enrichment.load_meeting_transcripts` uses it first, then
  `ingestion.irs.bmf_refresh`, `llm.votes.extract_votes` and `llm.claude.load_pass2`, `llm.usage.load_bronze`, `ingestion.meeting_lookup.store` and `ingestion.website_lookup.store`, `ingestion.municipal.load_council_officials` and `llm.enrichment.load_analysis_cache_to_bronze`; the other
  loaders (about 21 modules) move over under the same issue.
- **Still open on #2345:**
  - A swap backup's FK constraints should be dropped, with a short timeout, before its removal (needs a rebuild hold).
  - The other loaders still run `CREATE INDEX IF NOT EXISTS` (SHARE lock, blocks writes) and
    `ADD COLUMN IF NOT EXISTS` at start-up; move them onto the helper.
  - Loaders should make no schema change at run time. On December 15, 2026, 30 modules under `packages/*/src` still
    ran `ADD COLUMN IF NOT EXISTS` when they start. New columns belong in a one-off migration step (a loader's
    `--migrate`) run with a short `lock_timeout` and retry, so a normal run only inserts and updates.
  - Long analytical reads of tables that are swapped nightly (an intermediate model over `gold.event_documents`) are
    measured, and any that holds its share lock past 10 minutes is made incremental or narrowed.

## Next models

1. The keyword links (`int_transcript_keyword_topic`, `int_transcript_keyword_cause`, `topic_transcript_link`),
   keyed on new `video_id`s. A change to the curated topic seed rebuilds only these.
2. The next largest models in the nightly selector, by measured time (#2341). The selector's models, their sources and
   each source's change column are listed in [Nightly build inventory](./nightly-build-inventory.md), generated by
   `python -m hosting.nightly_inventory` (add `--run-results` after a build for the times).
