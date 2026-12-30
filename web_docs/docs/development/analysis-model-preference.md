---
title: Analysis model preference
sidebar_label: Analysis model preference
---

# Analysis model preference

When more than one AI analysis is loaded for the same meeting video
(`bronze.bronze_events_analysis_ai` is keyed on `(event_id, analysis_type, ai_model)`),
serving tables keep **one** decision set per meeting ([#519](https://github.com/getcommunityone/open-navigator/issues/519)).

## Rule

The ranking is the owner's, in the seed `dbt_project/seeds/analysis_model_rank.csv`
([#2699](https://github.com/getcommunityone/open-navigator/issues/2699), 2026-12-08). It replaced the
Gemini > Gemma > other pattern of #519:

| Rank | Model |
|---|---|
| 1 | gemini-2.5-flash |
| 2 | claude-haiku-5-5 |
| 3 | gemini-2.5-flash-lite |
| 4 | deepseek-flash |

A model not in the seed ranks after all of these. Ties break by newest `created_at`, then highest analysis `id`.
To change the order, edit the seed and rebuild the event marts.

## How it is applied

- **Bronze keeps every model's analysis.** Nothing is deleted from `bronze_events_analysis_ai`.
- **`int_preferred_event_analysis`** picks one analysis per meeting by the seed. The child marts (`event_decision`,
  `event_person`, `event_place`, `event_topic`, `event_bill`, `event_financial_item`) admit only that analysis.
  Since #2691 a child finds its meeting through the video, so a better analysis that arrives after the meeting was
  first built is admitted too.
- **Each child mart trims itself after every build** (post_hook `trim_to_best_model`). Per meeting video
  (`coalesce(event_meeting.video_id, analysis_id::text)`), it keeps the rows of the best-ranked model it holds and
  removes the lower-ranked rows ([#4841](https://github.com/getcommunityone/open-navigator/issues/4841): grouping by
  video matches `assert_one_decision_model_per_meeting_video` even when a video holds more than one pre-#2691
  `event_meeting_id`). A meeting is never emptied: a model's rows go only when a better model's rows for that
  meeting are present.
- **`event_meeting` refreshes its summary** (post_hook `refresh_meeting_to_best_model`) when the preferred
  analysis comes from a better-ranked model than the one the row was built from. The meeting keeps its id and
  `extracted_at`.
- **A leftover demo label is cleared from `event_meeting.body_name`** (post_hook `clear_demo_body_name`, last,
  [#5549](https://github.com/getcommunityone/open-navigator/issues/5549)). When `body_name` names Tuscaloosa and neither
  the meeting's place nor its city does, it becomes null. The table is append-only, so the rule runs on the stored rows.
  Other bodies keep their names. `assert_event_meeting_jurisdiction_not_tuscaloosa_demo` fails when one is left.

## Analysis ID sequence guard (#4841)

The append-only child marts (`event_decision`, `event_financial_item`, `event_bill`, `event_person`, `event_place`,
`event_topic`) build `extraction_key` as `<bronze_events_analysis_ai.id>_<item_id>`. After a bronze drop and reload,
the serial sequence can restart below IDs those append-only marts still hold, causing duplicate keys across different
meetings.

Both writers to `bronze.bronze_events_analysis_ai` (`load_analysis_cache_to_bronze` and
`load_meeting_transcripts.save_analysis`) call `ensure_analysis_id_sequence_above_event_marts(conn)` once before
inserting (`packages/llm/src/llm/enrichment/analysis_id_guard.py`). It takes a transaction advisory lock, checks the
highest referenced ID across `bronze.bronze_events_analysis_ai`, `gold.event_meeting`, and the six child marts, and
raises the sequence only when it sits below that floor (never lowers it and never deletes rows). The dbt singular test
`assert_bronze_analysis_id_seq_above_event_marts` checks the same invariant read-only.

### The 70 pairs that already shared an id

Before the guard, 70 decisions loaded from 2026-12-14 on took the key and `event_decision_id` of a decision from June 2026
or earlier about a different meeting. On 2026-12-21 the owner approved giving the older decision of each pair its own id;
nothing was deleted. `dbt run-operation repair_reused_decision_ids` does it in one transaction (a dry run by default):

- the older decision's `extraction_key` becomes `<old key>@<analysis_id>`, and its `event_decision_id` the md5 of that;
- its places, speakers, topics, causes, policy-question rows and past weekly edition lines move to the new id;
- a link saved with the shared id now opens the newer decision.

`event_topic` had 9 pairs of the same kind (topic rows from May and June 2026, and newer rows about other meetings).
`dbt run-operation repair_reused_topic_ids` gives the older row of each pair its own `extraction_key` and
`event_topic_id` in the same form. No other table stores that id, so nothing else changes.

## Known gap

A child mart only receives rows newer than its incremental watermark. If a better analysis is older than the
watermark (loaded before the mart's last build), its rows never arrive, so the meeting keeps the lower model's child
rows while its summary may already come from the better one. Re-extracting that analysis (a newer `extracted_at`)
brings its rows in.
