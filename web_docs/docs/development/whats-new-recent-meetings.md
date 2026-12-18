---
sidebar_position: 33
title: What's New recent meetings
description: How the homepage What's New rail includes recent meetings that are transcribed but not analyzed yet, and the choices behind it.
---

# What's New recent meetings

The homepage "What's New" rail listed only AI-analyzed meetings (`public.meeting_browse`). Analysis stopped in early
June 2026, so the rail froze there while hundreds of newer meetings were transcribed. Since
[#509](https://github.com/getcommunityone/open-navigator/issues/509) the rail also shows those meetings, labelled
**Not read yet** (was "Not yet analyzed" until #4566).

## How it works

- **dbt model** `recent_transcribed_meeting` (gold, published to `public`): one row per `video_id`, for a meeting
  with a transcript in `event_documents`, no row in `event_meeting`, a date in the last 180 days and not later than
  today. Primary key `video_id`; `jurisdiction_id` is a foreign key to `jurisdictions` (null when it doesn't resolve).
- **API**: `GET /api/meetings?sort=recent` with no topic, theme or question filter returns analyzed meetings and these
  rows together, newest first, under the same `state` / `city` / `q` scope. Unanalyzed items have `analyzed: false`,
  `meeting_id: null`, no counts, their `video_url`, and when they matched a curated topic or question, `evidence`,
  `evidence_label` and `jump_url`. A video that `meeting_browse` already serves is never repeated, so a meeting
  switches to its analyzed card as soon as it is analyzed. Dates later than today are left out on both legs.
- **Card**: a "Not read yet" pill, title, date, place and the recording link. No decision or topic counts.

## Decisions

- **Evidence is copied, never cut at request time.** The passage comes from `topic_transcript_link.evidence_passage`
  (first) or `question_transcript_link.evidence`, both cut in dbt with `<mark>` around the matched words. Production
  Neon has no transcript text ([#496](https://github.com/getcommunityone/open-navigator/issues/496)), so nothing reads
  `event_documents.content` in the API.
- **Non-meetings are filtered twice.** The junk-channel gate (`event_youtube_with_jurisdiction`) drops channels that
  aren't governments. Government channels also post promos and ceremonies, so the title must also name a public
  meeting (`meeting_title_regex`: council, board, commission, committee, hearing, workshop...). This is precision
  first: a real meeting with an unusual title is left off the rail rather than a parade shown as a meeting. On
  November 17, 2026 it kept 1,166 of 1,452 recent transcripts.
- **And the one "not a meeting" model.** "Assembly" is a meeting word (a borough or state assembly), so "WEMS Winter
  Concert Assembly", a school concert, passed the title test and was served as a recent meeting (release review
  v1.0.0-rc.1, [#4565](https://github.com/getcommunityone/open-navigator/issues/4565)). The model also drops every video
  in `int_not_a_meeting_recording` ([#3009](https://github.com/getcommunityone/open-navigator/issues/3009): recaps,
  highlight reels, ceremonies, and since #4565 school and community events with no meeting word), and applies that
  model's `event_title` rule to the title it serves. On December 18, 2026 that took 39 recaps and 4 school assemblies
  out of 6,782 rows. The singular test `assert_recent_transcribed_meeting_excludes_not_a_meeting` checks both, and
  that titles such as "Assembly Meeting" and "Village Board - 14 December 2026" stay.
- **180 days.** It covers the gap since analysis stopped and keeps the table small (about 0.4 MB with indexes). The
  rail only needs the newest few, and a `dbt_utils.recency` warning fires when nothing in it is newer than 14 days.
- **Only the unfiltered recent list.** Topic, theme and question filters are keyed on analyzed meetings
  (`meeting_topic_link`, `meeting_question_link`), so filtered lists stay analyzed-only.
