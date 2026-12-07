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

## Rules for every incremental model

- **Stable keys.** No `ROW_NUMBER()` over the whole table as a key, because an incremental row would get a number
  that clashes or shifts. `event_document_id` is now a 60-bit hash of `video_id`. Rows built before the change
  keep their old number until the next full rebuild. That's harmless, because consumers only join on it within a
  build.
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

The before-and-after nightly times are recorded on #2341.

## Next models

1. The keyword links (`int_transcript_keyword_topic`, `int_transcript_keyword_cause`, `topic_transcript_link`),
   keyed on new `video_id`s. A change to the curated topic seed rebuilds only these.
2. The next largest models in the nightly selector, by measured time (#2341).
