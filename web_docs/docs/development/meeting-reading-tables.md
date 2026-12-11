---
title: Meeting reading tables
description: The Claude Pass 2 meeting reads in the warehouse, how to load them and what each table holds (#3076).
sidebar_label: Meeting reading tables
---

# Meeting reading tables (#3076)

Pass 2 (`python -m llm.gemini.audio_extract analyze`, #3042) reads a stored transcript on Claude and writes
`data/cache/gemini_audio/<video_id>/pass2-v1-<stamp>-report.json`. These tables put those reads in the warehouse so the
home maps and topic pages can use them. Plan: [topic sentiment and diarization](topic-sentiment-diarization-plan.md)
section 7.

## Load

```bash
python -m llm.claude.load_pass2 --dry-run          # count only
python -m llm.claude.load_pass2                    # dev target: OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV; --database-url overrides
python -m llm.claude.load_pass2 --dir <cache dir> --include-failed
```

It only loads: reports whose code checks passed (all of them with `--include-failed`) and the transcript turns, numbered
T1, T2 ... exactly as Pass 2 numbered them. A rerun upserts onto the same keys. Names stay whole in bronze; privacy is
applied in dbt where data is served. Then build only the new models:

```bash
cd dbt_project && dbt build --profiles-dir . --select stg_meeting_pass2 stg_meeting_pass2_turn meeting_reading meeting_reading_vote meeting_reading_side topic_place_reading
```

## Tables

| Table | Grain | Primary key |
| --- | --- | --- |
| `bronze.bronze_meeting_pass2` | one report | `(video_id, prompt_version, run_at)` |
| `bronze.bronze_meeting_pass2_turn` | one transcript turn | `(video_id, transcript_id, turn_id)` |
| `meeting_reading` | newest passed read of a meeting | `(video_id, prompt_version)` |
| `meeting_reading_vote` | an item the body voted on | `(video_id, item_id)` |
| `meeting_reading_side` | a speaker's side on a sub-question | `meeting_reading_side_id` = md5(video_id, slug, turn_id, speaker_label) |
| `topic_place_reading` | topic, sub-question (or `all`), government | `topic_place_reading_id` |

Every mart row carries `video_id` and `video_url` (the source recording) and `loaded_at` (freshness), plus `state_code`
and `state`. Foreign keys: to `meeting_reading`, `civicsearch_topic` and `jurisdictions`.

## Privacy and what `public` shows

- A turn Pass 2 flagged (possible minor or student, a speaker's own illness or personal case) is dropped from
  `meeting_reading_side`. Only for, against and asked-question sides are kept.
- `speaker_display` is a roster official's full name only when the heard surname matches exactly one current
  `person_government` row of the meeting's own government. Otherwise "First L.", or null (a title and surname gives null).
- The `public` views are `meeting_reading`, `meeting_reading_vote`, `meeting_reading_side` and `topic_place_reading`.
  `public.meeting_reading_side` has **no raw quote**. It serves `quote_served`, the name-filtered quote (#3085), and
  `quote_name_filter` (`kept`, `cut`, `held_back`, `official`). The raw `quote` stays in gold.
- **The name filter** (dbt macro `dbt_project/macros/meeting_reading_name_filter.sql`, run inside the
  `meeting_reading_side` model; heard names from `int_meeting_reading_heard_name`, officials from the
  `person_government` roster) is a SQL port of the review-page patterns in `llm.gemini.pass2_review`, with a hold-back
  rule on top. For a speaker whose group is not `official` or `staff` it removes email, phone and street addresses,
  cuts every full name the transcript heard for the meeting's non-official speakers (and their surnames) to "First L.",
  cuts introduced names (introductions, greetings, a name before an address, a name that opens the quote, relations,
  names spelled letter by letter), then **holds the quote back** (`quote_served` null, the side still counted) when it
  still holds a capitalised run of two or more words that is not a title, a place or body word, a body or place the
  meeting named, or an official. Privacy over completeness: a held-back quote is a lost quote, a served name is a leak.
  Surname-like last words (Park, Church, Lane, Hall ...) prove a place only after "the", in a run of three or more
  words (initials, titles and a sentence-opening capital not counted) that also holds a filler, place or body word before
  the last ("First Baptist Church"), or when the meeting named the place; otherwise the quote is held back. A first name
  that is also a month, state or filler word ("June Park", "Georgia Lane") gets no exemption. A title plus a surname alone
  ("Mr. Pruitt") and "the Corin Park family" are served (known gaps, tracked in #3116). Official and staff quotes still get the
  heard-name cut for residents. A lower-case name is not caught by the hold-back (the transcripts are cased).
  Flagged sides never reach it. Tests: `assert_meeting_reading_name_filter_fixtures` (one seeded string per leak shape;
  the fixtures live in the test, never served), `assert_meeting_reading_side_no_heard_private_name`,
  `assert_meeting_reading_side_held_back_has_no_quote`.
- They are classified `NON_SERVING` for Neon and Lakebase: nothing is published until the owner decides.

## Place and coverage

The place is the government the recording is attached to (`meeting_video_jurisdiction`), keyed as `topic_place_meeting`
keys the topic maps: `jurisdiction_id`, with `geoid`, `county_name`, `latitude` and `longitude`. A county has its geoid;
a city is placed in its county on the map by point in polygon. A read meeting with no attached government is left out
of `topic_place_reading` (20 of the 60 loaded on 2026-12-10).

`meetings_read` counts every meeting read at the place; `meetings_discussed` is `topic_place_meeting.meetings`;
`recorded_meetings` is all recorded meetings there; `meets_floor` is 20 recorded and 3 discussed. The counts belong to one
load and are not a period: do not rank or compare them as raw counts (CLAUDE.md, "Trends Are Shares").
Votes are on the `all` row only. Where an item has two votes, the earlier one is kept.

## Free gate before the paid read (#3099)

`python -m llm.gemini.audio_extract gate --meetings <ids.json> --out <rows.json>` scores each meeting for free from the
topic links, the timed captions and the stored Jev topic screens, and writes `read` or `skip` with a reason,
`keyword_hits`, `minutes_with_hits`, `substantive_minutes` and a `priority`. `batch --gate` reads only the `read`
meetings, most substantive first, and logs the skipped ones. A substantive meeting is always read whole.

Measured on the 60 meetings already read (truth: their Pass 2 report has an item, side or vote on a Tier 1 topic), the
captions cannot tell a passing mention from a short agenda item: a vote on a data center item can be one phrase hit, and
7 of the 60 meetings with no content also have 1 to 4 hits. So the default skips nothing the captions show (0 of 60,
0 of 292 unread Alabama meetings). `--max-skip-hits N` loosens it; at 1 hit it skips 6 of 60 and loses 3 meetings with
sides or votes, at 2 it skips 10 and loses 4. On the 292 unread Alabama meetings (285 caption hours) the same limits skip 0, 60 (52.8 caption hours) and 118 (100.7 hours); the 60-meeting loss rate says those skips would lose real content too, so they stay off. The Jev screen only rescues toward `read`; it does not separate them.
