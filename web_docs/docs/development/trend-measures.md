---
title: Trend measures
description: The rule for every trend on the site, a topic or term rising or falling. Use the share of recorded meetings and mentions per meeting, never a raw count, because what we record keeps growing.
---

# Trend measures

Issue: [#2558](https://github.com/getcommunityone/open-navigator/issues/2558). Owner's rule, 8 December 2026.

## The rule

When the site says a topic, a question or a term is **rising, falling, up or down**, or compares two periods or two
places, the measure is one of these two:

1. **The share of meetings:** meetings where it came up, divided by **all the meetings we recorded** in the same place
   and period. "Data centers came up in 4% of recorded meetings this year, up from 1.5% last year."
2. **Mentions per meeting:** how many times it came up, on average, in the meetings where it came up at all. This shows
   whether people talked about it more, not only in more places. Counted per meeting and averaged per place and year since #2559 (below); served next to the share.

**Never a raw count.** The number of meetings we hold changes with our sources, not with what governments are doing.
On 8 December 2026 the LocalView load (#2500) took our searchable meeting transcripts from 210,668 to 356,702 in one
night. A raw count "rose" for every topic that night, and none of it was news.

**Both sides sit in the same state (#5237).** Some transcripts name the wrong state: LocalView files Hammond, Indiana under
Illinois. Reviewed corrections fixed the recorded side, but topic links took their place from the transcript, so on
2026-12-24 3,402 recordings in about 20 towns counted for one state's topics and another state's meetings.
`int_transcript_place_correction` now lists those recordings with the reviewed state, and the topic links and
`topic_meeting` use it. It is built every night before the topic scan, so a new correction reaches the topic pages the next
morning. `assert_topic_meeting_state_matches_recorded` fails if the two sides ever disagree.

## What may still use a count

A plain statement of size is not a trend, and may use the count: "Homelessness came up in 25,474 meetings." So may
lists and rankings of the most-discussed topics. A count must never be compared across periods or places, and must
never be read as a rise.

**One count per topic (#4567).** Topic meeting counts on `/api/topics` (Browse Topics, `/stories`), caption-facts and
the maps are the dated meetings with a state in `topic_meeting_year`, so a topic shows the same number on every page. A
theme with no `topic_meeting_year` rows falls back to the browse marts; a city count stays on the place mart.

**One disputed rule (#4567, #4618).** The "Disputed decisions" lens and its `contested_count` on `/api/lenses` share
`contested_where` (`api/routes/lenses.py`) with the "Most disputed" list (`GET /api/decisions?sort=contested`,
`api/routes/decision_browse.py`): decisions from the past two years (`occurred_at >= current_date - 730`) with a split
vote (yes and no both recorded), or, with no vote on record, at least two differing views raised. A unanimous vote
(such as 5–0 or 4–0 with an abstention) and older decisions are left out of both, even when `window=all`.

**One reading for who spoke and what was decided ([#5615](https://github.com/getcommunityone/open-navigator/issues/5615),
29 December 2026).** The topic screens used to mix two AI readings, so the headline said 197 data center meetings had public
comment while What happened said 1,301. Now each fact has one source, and a test compares the screens
(`tests/db/test_topic_one_reading_5615.py`):

- **Where the public spoke, and on which side.** The headline, What happened, Who spoke, What was said, the maps and their
  quotes all count `v4_stance_ctes` (`api/topic_readings.py`), which reads `proposition_meeting_reading`. It counts only the
  topic's own meetings (`topic_meeting`), and a meeting recorded under two video ids once.
- **What was said** lists the topic's own meetings, so its total is the topic's total. **In passing** counts only meetings we
  have read. `/api/topics/{topic}/meetings` gives how many that is (`read_total`). The chart on that screen puts each
  meeting in one group, so its boxes add up to the total.
- **What was decided.** What happened, Votes, the timeline, the decisions list and the labels on What was said all count
  `topic_action` (`api/topic_actions.py`). An action the older reading found is kept when the newer reading of the same meeting
  shows the same kind of action. Where there is no newer reading, or it says a decision was made but not which, the older one
  must be at least 80% sure. Candidate forums, election coverage, recaps, news conferences and interviews never show an action.
- **Water fluoridation** votes also need words about a vote next to "fluoride", and nothing about buying, equipment, fees or
  grants. A notice that pickleball courts are closed is not a vote to stop them.

Nationwide, before and after (local copy of the data, 29 December 2026; no new AI reading was run):

| Topic | Meetings where the public took a side: headline | The same, on What happened | Meetings with an action | What was said: total | In passing |
|---|---|---|---|---|---|
| Data centers | 197 → 184 | 1,301 → 184 | 311 → 175 | 11,012 → 9,358 | 9,521 → 533 |
| License plate readers | 90 → 87 | 243 → 87 | 312 → 202 | 6,792 → 6,385 | 6,277 → 381 |
| Short-term rentals | 187 → 185 | 858 → 185 | 1,174 → 643 | 15,884 → 14,930 | 14,640 → 1,203 |
| Homelessness and shelters | 1,311 → 1,282 | not shown → 1,282 | not read | 60,809 → 56,459 | 54,159 → 6,525 |
| Traffic safety | 660 → 638 | not shown → 638 | not read | 46,730 → 43,610 | 42,600 → 4,302 |
| Guns | 126 → 123 | 432 → 123 | 551 → 289 | 21,716 → 20,136 | 20,171 → 2,672 |
| Pickleball | 87 → 84 | 279 → 84 | 654 → 388 | 15,506 → 14,620 | 14,688 → 1,386 |
| Water fluoridation | 33 → 31 | 106 → 31 | 86 → 14 | 1,403 → 1,313 | 1,259 → 159 |

Access to health care, jobs and workforce, and entertainment have no reading yet, so no meeting there is "in passing".

**What the action rule costs.** It drops 1,377 of 3,088 actions on these topics. 639 go because the newer reading of the same
meeting shows no action, and 533 because only the older reading can say and it is under 80% sure. We read two random samples.
Of 16 the newer reading overruled although the older one was at least 80% sure, 2 or 3 could be real votes: some real votes
are missing. Of 20 kept, most are real votes on the topic. The weak spot is pickleball, where the older question also counts
finished courts as moved forward.

## Minimums

A share is only shown when both sides rest on enough meetings. Otherwise a single meeting could swing it:

- at least `MIN_RECORDED_MEETINGS` (20) recorded meetings in each period and place (`api/routes/topic_yoy.py`,
  `api/routes/topic_timeline.py`);
- at least `MIN_TOPIC_MEETINGS` (3) meetings on the topic across the two periods.

A row below them is listed as not comparable, never shown as a trend. The same minimums hold for places compared on a
map: a state or county with fewer than 20 recorded meetings or fewer than 3 on the topic is left plain, and its hover says
it is too few to compare (#3202).

## Where each feature stands

| Feature | Measure | Status |
|---|---|---|
| Year over year (`/api/topics/yoy`) | `topic_meeting_year` ÷ `recorded_meeting_year`, last full year vs this year to date | Follows the rule |
| Topic timeline and dumbbell ([story charts](story-charts-timeline-dumbbell.md)) | The same share, per year, state or government | Follows the rule |
| Story captions, "where it is rising" (`/api/topics/{slug}/caption-facts`) | The same share | Follows the rule |
| Trending terms, "rising" ([trending terms](trending-terms-and-hot-words.md)) | Rise in the share of recorded meetings that say the term (`trending_term.share_a`, `share_b`) | Follows the rule |
| Topic maps' meetings shading, home and story ([map colour rule](map-colour-rule.md), #3202) | `topic_meeting_year` ÷ `recorded_meeting_year` per state or county, all years, same governments; plain below the minimums | Follows the rule |
| The Local issues map's ranked list, "States, highest first" (29 Dec 2026, #5597) | The map's own shares: `topic_meeting_year` ÷ `recorded_meeting_year` per state or county, all years. Shown only while the map is colored by them, never for who spoke for or against; places below the minimums are left out and counted | Follows the rule |
| Mentions per meeting (`/api/topics/yoy`, `/api/topics/{slug}/timeline`) | Per meeting in `int_transcript_keyword_topic_mentions`, averaged per place and year in `topic_meeting_year.mentions_per_meeting`; shown only where the share is comparable | Follows the rule (#2559) |

## For new work

**The numerator and the denominator must count the same meetings (#2596, 8 Dec 2026).** `recorded_meeting_year`
counts every dated transcript in `event_documents` (LocalView, OpenPublica, YouTube captions and the rest) plus the
YouTube meetings that data center mentions read, placed the way the topic counts place them. The catalog is
`int_recorded_meeting`. A meeting whose state and name match one government city or town takes that government,
even when a same-named town or city also exists; `municipality` counts as city or town. When the city and the town
are both governments, the city is used. Consolidated names such as Indianapolis come from
`consolidated_government_alias`. Reviewed YouTube overrides (`int_youtube__attribution_override`, including
unattributed `NULL` rows, #4678) and hand-checked wrong-state source placements (`source_place_correction`, such as
Hammond, IN filed under Hammond, IL, #4669, and the single-government fixes in #4678) win ahead of catalog and name
matches. A school-district meeting is not placed on the city of the same name. Rebuild
`recorded_meeting_year` after that placement changes (#4660). Before #2596 it counted
YouTube transcripts only, so OpenPublica raised topic counts but not the denominator (Texas, jobs and workforce, 2026:
"85.9%"). The dbt test `assert_topic_meetings_within_recorded` fails if any topic, state and year has more topic meetings
than recorded meetings. A share is also only as good as the tagging behind it: a source the keyword tagger hasn't scanned
lowers that year's share and fakes a rise the next year (#2620).

*2026-12-18 (#2620):* the cause was in the tagger: it scanned only transcripts newer than the newest one it had tagged, so
a backfill with an older `created_at` was never scanned. It now scans the transcripts its scan log
(`int_transcript_keyword_scan`) doesn't hold, whatever their `created_at`, and a dbt test fails when a source has
transcripts in a year and no topic row. Shares built before the one-time re-scan still carry the gap. See
[incremental nightly build](incremental-nightly-build.md).

Any new trend (a chart, a caption, a ranking by change, an alert) reads `recorded_meeting_year` (or the same
denominator for its grain) and shows the share, or mentions per meeting once #2559 lands. A pull request that compares
raw counts across periods or places is asked to change in review.

## One meeting, one count (#3218)

The same government meeting can reach us more than once: as a YouTube video (our catalog or LocalView), as a meeting
platform's captions (Granicus), and as an Open Publica meeting (`openpublica:<id>`). Counted per copy, one meeting
moved shares two or three times. The dbt model `meeting_source_map` gives every copy one `meeting_key`, and the share's
two sides count keys: `recorded_meeting_year` and `topic_meeting_year` keep one row per key (the main copy first) and
date it by `meeting_source_map.meeting_date`.

Search (`/api/search`, `meetings` and `documents`) lists and counts one result per key too (#3271, see [Unified search](../guides/unified-search.md)).

**The rule: no match beats a wrong merge.** Two YouTube videos merge only by the rule under
[Two YouTube videos of one meeting](#two-youtube-videos-of-one-meeting-3272). An Open Publica copy is merged only onto a
YouTube or platform copy, on evidence:

1. **Same recording.** Open Publica's own source is our YouTube video.
2. **Same clip.** Open Publica's source is the Granicus clip (portal and `clip_id`) whose captions we hold.
3. **Same spoken lines.** The two transcripts share their words (`int_meeting_copy__overlap`). Each is cut to its first
   and last 8,000 characters (about the first and last 10 minutes), split into 6-word runs (one in four kept, chosen by
   its hash so both copies keep the same ones), and runs found in more than 3 of the candidate transcripts (the pledge,
   "all in favor say aye") are dropped. The score is the shared runs over the smaller transcript's runs. Candidates are
   the same government with the YouTube date up to 45 days before Open Publica's earliest date or after its latest
   (dbt var `meeting_copy_days_before`, #5709; it was 7 days before to 2 days after).
   Only each Open Publica meeting's best-scoring candidate can match, and only when the evidence agrees:
   - **strong overlap on its own:** a score of at least 0.20 with at least 60 shared runs; or
   - **some overlap and a date that agrees:** a score of at least 0.05 with at least 15 shared runs, and the YouTube
     catalog or title date within one day of Open Publica's title, corrected or raw date.

A date, a title, a body name or a length never merges two copies on its own. Open Publica's date is too often the day
the video was posted (see the measurements below), and our YouTube dates can be the upload day too: Birmingham's
2026-04-28 council meeting is on YouTube dated 04-29, and two committee meetings held on 04-27 are dated 04-28. On the
same day, the same place often meets twice (a council and its committee, a commission and its planning board), so the
date only narrows the search.

**Which date wins.** A matched meeting's date is the YouTube or platform copy's date, with the date written in the
YouTube title preferred when it falls up to 7 days before the catalog date. When the YouTube title has no date, the
catalog date is the upload day, so an earlier Open Publica date (up to 45 days) is taken instead (#5709): a recording is
posted after its meeting, never before. An unmatched Open Publica
meeting whose recording is a Granicus clip we hold takes the clip's date. `stg_openpublica__meetings.title_meeting_date`
keeps the date in Open Publica's title beside their raw date (bronze keeps the raw value unchanged); it is evidence, not
a correction by itself, because they write most titles from the same date.

**Measured on 2026-12-11** (local warehouse, read-only SQL):

- **Open Publica's date.** The date in its title differs from its `meeting_date` in 1,157 of 64,206 titled meetings
  (1.8%; Alabama 2 of 804). Where we hold the government's own Granicus clip for the same recording (604 meetings, 8 in
  Alabama), Open Publica's raw date differs from the clip's in 93 (15.4%; Alabama 0), almost always 1 to 5 days late.
  The title usually repeats Open Publica's own date, so it can't correct it alone.
- **Candidates.** 18,680 YouTube–Open Publica pairs fall in the date window (675 in Alabama); 2,998 share at least one
  sampled run. The old rule, same place and same exact date, would have taken 4,802 pairs, with 985 Open Publica meetings
  matching more than one video.
- **Matches.** 2,486 Open Publica meetings merge by transcript overlap (118 in Alabama) and 1,080 by same recording (202 in
  Alabama; 8 of them have a transcript we count). No Open Publica clip matches a Granicus copy we hold captions for yet
  (`same_clip`: 0). Between scores 0.05 and 0.15, every pair we found to be two different meetings (a city council and a
  county commission two days later, a planning commission and a utilities board a week apart) had dates that disagree,
  so those stay apart; below 0.05, true copies (Spanish-language versions, part 2 videos) are left unmatched rather than
  risk a wrong merge.
- **Dates corrected.** 676 Open Publica meetings take a different date than Open Publica's corrected `meeting_date`
  (Alabama 9): 589 from the matched YouTube copy and 87 from the Granicus clip. Against Open Publica's raw date, 861
  (Alabama 10).

### Two YouTube videos of one meeting (#3272)

A meeting can be on YouTube twice: uploaded again, clipped, or posted as "Part 1" and "Part 2". Candidates are videos of
the same government on the same date whose titles match once the part number, "re-upload" and the language are taken out
(`int_meeting_copy__youtube_group`). Then `int_meeting_copy__youtube` merges them by one of two rules:

- **Same words (`same_title_overlap`).** 60 passages of 40 characters, evenly spaced through the shorter transcript, are
  looked for word for word in the longer one (`int_meeting_copy__youtube_pair`). At least 40% must be there. The longest
  video is the main one. A transcript under 1,500 characters proves nothing.
- **Different part numbers (`same_meeting_part`).** The titles say "Part 1" and "Part 2", or "1 of 3" and "2 of 3". The
  lowest part is the main one. A video with no number is the first part only when no other video is numbered 1. A group
  with one part number twice, and different words, is left alone.

**Why the title and date aren't enough.** Of 4,661 pairs with the same title and date (2026-12-23), 2,645 share almost no
words (under 5% of passages): two boards under one title, a wrong date on one copy, or a second half nobody labelled. The
other pairs fall clearly on one side: 1,792 share 40% or more, and only 224 lie between. Those 224 stay apart.

**Checked by hand.** In 120 merged pairs, 70 of them scoring 40% to 60%, the shared passages come in the same order in
both videos (in 117 pairs at least 9 in 10 do; the lowest is 77%), and the openings of the lowest three are the
same speech, so we read all 120 as one recording. Different meetings share set phrases, not an order. All 70 part groups sampled
name one meeting. `assert_meeting_copy_youtube_known_pairs_3272` holds 14 of the closest matches and 12 pairs that
are different meetings.

**Parts are one meeting, not one recording.** They count once, and a topic heard in any part counts for the meeting. Each
part keeps its own page, its own search result and its own transcript, and the paid read may still read each part.
Mentions per meeting and trending words read the part the count keeps, so words said only in another part are not in them.

**Effect (local warehouse, 2026-12-23).** 5,133 later parts and 1,755 copies no longer count on their own, so recorded
meetings go from 353,113 to 346,225 (2.0% fewer: 2.2% in 2018, 1.0% in 2025, 0.6% in 2026). Topic meetings fall 0.7%,
less than recorded meetings, because most topics are heard in one part only. Shares rise slightly, most in older years.

#### Under two titles, or on two channels (#3010)

A council and a local station can post the same meeting under different titles, and a city can post each agenda item as
its own clip. `int_youtube_transcript_fingerprint` keeps a small sample of each transcript's 6-word runs (one in 16,
chosen by hash), and `int_meeting_copy__youtube_overlap` compares every two videos of one government within 3 days. They
are one meeting (`same_words`) when the shorter one shares with the longer one at least:

- **50% of its runs, on the same date**; or
- **90%, when the dates are 1 to 3 days apart** (one copy often carries its upload day).

*Measured on 2026-12-23* on 490,109 pairs. On one date, 5,801 pairs the title rules had not merged score 60% or more, 636
score 40% to 60% and 457 score 20% to 40%. Read by hand, those of 50% and over are second uploads and clips (San Bruno,
Yuba City and Emeryville post one per agenda item). Under 40% many are different meetings: a closed and an open session,
or two committees on one day. Days apart need 90% because a city channel can show the same filler before two different
meetings (Atlanta, 58%). `assert_youtube_copies_counted_once_3010` fails when a 90% pair still counts twice.

**One meeting is every video these links join.** Each copy points at one longer video. When a part is also a copy of the
full recording, all the parts take the full recording's key (North Miami, FL).

**Effect (local warehouse, 2026-12-24).** 5,728 more videos no longer count on their own, so recorded meetings go from
346,225 to 340,497 (1.7% fewer: 2.2% in 2018, 1.4% in 2025, 0.8% in 2026). Topic meetings fall 1.0%. No meeting that was
already joined came apart.

**Comments and data center meetings use one recording.** `meeting_comment` and `data_center_meeting_mention` leave out a
recording when they hold another one with the same words (`int_meeting_copy__youtube_direct`), so a speaker is not counted
twice. They keep the recording Jev has read, else the longer one. Parts of a meeting all stay: each has its own words.

*Comments, local warehouse, 2026-12-24.* 216,974 comments become 212,177. The national count of heated turns on data
centers goes from 1,186 to 1,018, and 14 of 56 top concerns no longer have the 20 speaker turns the rule asks for. The
largest copies read almost the same number of speakers twice (Reno, NV on 2026-04-22: 71 and 68).

*Data center meetings, local warehouse, 2026-12-24.* 10,517 recordings become 10,335: 182 copies leave and none is added.
Open Publica recordings that match a YouTube one (about 235) are not covered here.

#### Left unmatched on purpose

Open Publica copies whose words overlap under 5%: 15 nationally have a video within a day
and a score between 0.02 and 0.05. Read by hand, some are the same meeting (Tuscaloosa, Plano) and some are not (a San
Francisco board meeting and a news clip), so no rule is safe. Open Publica meetings with no transcript match by
recording or clip only; they are never counted as recorded meetings, so they don't move a share.

## Mentions per meeting: how a mention is counted (#2559)

`int_transcript_keyword_topic_mentions` has one row per meeting and curated topic that `int_transcript_keyword_topic`
links, with `n_mentions`. It reads the same transcript the link was made from (the video's longest) and that
transcript's `content_tsv`.

- **A phrase is its English lexemes at their offsets**, so case doesn't matter and a stop word keeps its gap ("center of
  the data"). A mention is a place where every lexeme of a phrase sits at its offset.
- **No double counting.** A mention inside a longer mention of the same topic is one mention ("data center" inside
  "hyperscale data center"). Two phrases that match the same words count once ("data center" and "Data Centers").
  Overlapping mentions that aren't nested each count.
- **Long transcripts are read in pieces.** Postgres keeps no word position past 16,383 in a tsvector, so counting from
  `content_tsv` missed most of a long meeting: on 119 transcripts over that length it gave 1,475 data center mentions of
  about 3,305. Long meetings also grew from 10% of transcripts in 2016 to 31% in 2026, which would bend any trend. A
  transcript over 60,000 characters (`topic_mentions_piece_chars`) is now read in pieces of that size, and the same 119
  give 3,327. A phrase cut in two by a piece's edge is missed. (Checked 2026-12-16 against a plain text search.)
- **Every counted link gets a row.** It is 0 when no phrase is found at its positions, so a re-scanned link never keeps
  an old count.
- **Speed.** Matching is one group-by over the phrase lexemes' positions, with no per-position lookups. A synthetic test
  of 1,000 dense transcripts × 5 topics ran in 32 seconds on a local Postgres 16.
- **Several cores (#4055).** Cutting long transcripts into words runs on parallel workers. On the same 5,000 meetings the
  query took 90 seconds instead of 180, and on 2,500 meetings it gave exactly the same counts (2026-12-16, read-only on the
  local warehouse, with other jobs running). At that rate, a full recount of about 311,000 meetings would take about 1.6 hours.
- **5,000 meetings a run.** Each dbt run counts at most `topic_mentions_max_videos` meetings that aren't counted yet,
  were re-scanned since, or were counted an older way (`count_version`). Runs of 20,000 and 10,000 with many long transcripts passed the 5 GB `temp_file_limit` (2026-12-16). The first count takes about 63 runs; after
  that a nightly run keeps up. Until a link has a row it isn't counted yet, which is not the same as zero mentions.
- **Tests.** A dbt unit test holds these answers: case, nesting, duplicates, a stop-word gap, the longest transcript
  only, and no rows for non-curated topics. The same SQL was checked on a local Postgres 16 with that fixture.

### The yearly average and the API (#2559)

`topic_meeting_year` carries, per topic, government and year: `mentions_counted_meetings` (topic meetings whose mentions
are counted), `mentions_total` (their mentions summed) and `mentions_per_meeting` (total ÷ counted, 3 decimals, null when
none is counted). A scope's average is `sum(mentions_total) / sum(mentions_counted_meetings)` over its governments, never
an average of averages. Only counted meetings are on either side, so a backlog is never read as zero mentions. Data
centers has no mentions model, so it has no average yet.

The API shows the average only where the share is comparable, with the same minimums: at least 20 recorded meetings in
the place and year, at least 3 topic meetings, and at least 3 of them counted. Under them the field is `null` and the page
says it isn't comparable (a count above its denominator is a broken join and is never shown).

- `GET /api/topics/yoy`: `mentions_per_meeting_a`, `mentions_per_meeting_b` for each topic, only when `comparable` is true.
- `GET /api/topics/{slug}/timeline`: `mentions_per_meeting` and `mentions_counted_meetings` for each year.
- The data center page keeps its own `mentions_per_meeting_by_quarter` (`/api/data-centers/comments`).

Show it beside the share, never alone: it is an average among the meetings where the topic came up, so it says whether
talk grew, not whether more places talked.
