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

## A place's own list (#4605)

A place's meeting list (`GET /api/meetings?jurisdiction_id=…&sort=recent`, read by the town front page's "Latest
meetings" and the town Meetings tab) used to stop at the 180-day window, so a place whose meetings we held from earlier in
2025–26 showed nothing: Philadelphia had 90 recorded meetings in 2025–26 and an empty list. Since
[#4605](https://github.com/getcommunityone/open-navigator/issues/4605) two more legs join **only that list** (a
`jurisdiction_id` with `sort=recent` and no topic, theme or question filter). State, city and national lists are
unchanged.

- **Transcribed meetings from 2025 on**: dbt model `place_transcribed_meeting` (gold, published to `public`). One row
  per `video_id`, read from `int_recorded_meeting`, the recorded-meeting catalog that `recorded_meeting_year` counts
  (every transcript source: YouTube captions, LocalView, Granicus and Open Publica, with the junk-channel gate), with
  `meeting_title_regex` and not in `event_meeting`, for meetings dated 2025-01-01 to today whose place resolves in
  `jurisdictions`. An Open Publica meeting is left out: the town page lists those in its own Open Publica section,
  so none shows twice. An archive.org recording (`ia:<identifier>`, #5700) is listed under the government
  `meeting_internet_archive` gives it, and left out when it is a copy of another recording. A meeting placed only by its transcript's source (LocalView, Granicus), or one the YouTube
  catalog places in another government, is listed only when its title names its own
  place, and a title naming "[place] County" or "[place] Township" only on a county or a town: LocalView files a
  regional channel's videos under one town (New Brunswick NJ held Linden, Edison and Middlesex College meetings) and
  Hammond, Indiana meetings under Hammond, Illinois, which is left out until
  [#4669](https://github.com/getcommunityone/open-navigator/issues/4669) corrects it. A video in the YouTube catalog keeps
  that catalog's place (its reviewed attribution overrides, the place the topic maps use), and that catalog's path
  stays as a fallback, so no meeting the list showed before drops off or moves. Until
  [#4658](https://github.com/getcommunityone/open-navigator/issues/4658) it read only the YouTube catalog, which left
  17,478 placed 2025-on meetings in 716 places (mostly LocalView videos) off their place's list. No transcript text and no evidence passage. Primary key `video_id`; `jurisdiction_id`
  (not null) is a foreign key to `jurisdictions`. The API never repeats a video the recent or the analyzed leg lists.
  The card is the same "Not yet analyzed" card, with its date and recording.
- **Meetings read from meeting platforms**: dbt model `place_platform_meeting` (gold, published to `public`) over
  `gold.platform_meeting` (CivicPlus Agenda Center, CivicClerk, Granicus, Legistar, Swagit, Vimeo, IQM2). One row per
  platform meeting dated 2025-01-01 to today that links an agenda, minutes or a video (a video-only row's title must name
  a public meeting, because a government's Vimeo channel also posts festivals and sports). Primary key
  `platform_meeting_id`, also a foreign key to `platform_meeting`; `jurisdiction_id` (not null) is a foreign key to
  `jurisdictions`. The card says what it links to (`record_label`: Agenda, Minutes, Video, or two or three of them, such as
  "Agenda and minutes"), names the platform ("Posted on the government's Legistar page") and opens `source_url`, the
  meeting's page on the government's platform. It never says transcribed or analyzed and shows no counts.
  A town's front page never gives one of these a picture card: they are rows in its compact meeting list, and in the feed a
  small card with the date, the name and the records link (#5777). A title that is only "Agenda" or "Minutes" is replaced by
  the board's name when we hold it, else the row says "Public meeting".
  A row whose agenda or minutes are already on a listed recording's own page is left out, so a meeting shows once
  (#5760). Two boards that met the same day both stay.

### Deduplication

Precision first: a distinct meeting is never dropped on a guess.

1. **Within the platforms**: rows for the same place, date and body name are one meeting, for example a Granicus event
   and its clip, or "Board Workshop on 2026-12-04 9:00 AM" on Granicus and "Board Workshop" on Legistar. The key
   (`platform_meeting_body_key`) keeps letters and digits only and drops dates, times, "on", "at" and a Granicus field
   prefix ("Name, "). The row with the most records wins. A CivicPlus Agenda Center row is one file, keyed by
   the file's own id and never by its board (`platform_meeting_file_key`, #5716): only copies of one file merge.
2. **Against the meetings the list already holds** (transcribed or analyzed, same place and date): a platform meeting is
   the same meeting when both body types are known and equal (`meeting_body_type_pattern`, the classifier
   `meeting_body_type` uses), or when a body type is unknown and the place has exactly one listed meeting and exactly one
   platform meeting that day. dbt drops those rows. A CivicPlus file matches only by that one-to-one rule: its board's
   type is shared with other files that day.
3. **Against Open Publica**: the same rule fills `openpublica_meeting_id`; the API leaves those rows out when it lists
   Open Publica meetings (`include_openpublica`). The day compared is `meeting_source_map`'s, because Open Publica's own
   date is often a day late and the meeting then showed twice (#5707).

### What these legs don't change

- **No trend uses them.** `recorded_meeting_year`, `recorded_meeting_quarter` and every share are built from their own
  sources, unchanged. Trends stay shares of recorded meetings (`trend-measures.md`, #2559). A test checks the trend
  models never read the two new tables.
- **LocalView's 2006–2023 meetings are not added**: the window starts 2025-01-01.
- **Build-time window**: both tables cut at today when dbt builds them, and the API re-checks today on every request. A
  meeting transcribed or analyzed after the build may show once as a platform card until the next build.
- **A missing table** (a serving database that has not published them yet) serves the list without both legs.
- **The platform leg follows `gold.platform_meeting`**, which is rebuilt by hand until #4589. Its rebuild on 2026-12-18
  (418,993 meetings, up from 37,889) took the leg from 18,923 to about 335,000 rows, so rebuild `place_platform_meeting`
  after `platform_meeting`.
