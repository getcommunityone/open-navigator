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
  `public.meeting_reading_side` has **no quote**; the filtered quote comes with #3085. The quote stays in gold.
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

## Haiku caption screen after the free gate (#3140)

`python -m llm.claude.topic_screen --meetings <ids.json> --out <rows.json> --cap-usd <x>` reads each meeting's stored
captions (`bronze.bronze_event_youtube_transcript.segments`, one line per about 30 seconds) once on Haiku 5.5. For each
Tier 1 topic it says whether the meeting has an agenda item, hearing, vote, public comment or sustained discussion on it,
and backs each yes with a quoted caption line and its timestamp; code checks the quote is in the captions and takes the
timestamp from where it finds it. `decision` is `read` when any topic is yes, else `skip`. It errs toward `read`: no
captions, captions too long to send, an unusable reply, or a yes whose quote is not in the captions all give `read`.

How the two screens combine: the free gate comes first and costs nothing, but it reads everything by default (a
passing mention and a one-line vote look alike in phrase hits). The Haiku screen is the one that skips. Run it on the
meetings the free gate keeps, and send only its `read` rows to `audio_extract batch`. A Haiku read costs about
a tenth of a cent to a cent and a half a meeting, against about $0.08 for a Gemini transcript. The cap is enforced like
`audio_extract`: the worst case of each call is reserved on disk and checked against `--cap-usd` before it is sent, the
spend goes to `record_llm_call`, and the instructions are a cached prefix. The cap covers the listed meetings in total:
what earlier runs paid for them (saved rows) or may have paid (a reservation left by a crash) counts first, and an
attempt with no usage is counted at its worst case. A saved row is reused on a rerun for free. A call the API refused
(not billed) is not saved, so a rerun screens that meeting. A failed call, or a yes on a topic id the code doesn't
know, gives `read`, never `skip`.

Measured on the 60 meetings already read (truth: their Pass 2 report has an item, side or vote on a Tier 1 topic; 50 have
content, 46 of them sides or votes): it flagged all 50 (recall 100%, including all 46 with sides or votes). It skipped 3
of 60 (5%), all of them meetings with no Tier 1 content (3 of the 10 such meetings). The prompt leans toward `read`, so
the skip rate is low by design. Cost was $0.149 for the 60 ($0.0025 a meeting). Five of the 60 have no stored captions
and are `read` without a call.
