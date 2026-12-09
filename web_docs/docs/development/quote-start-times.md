---
title: Quotes start the video at the quote
sidebar_label: Quote start times
description: Which quote cards pass start_seconds to the player, how the pickers prefer a timed quote, and the measured share that starts at the quote.
---

# Quotes start the video at the quote

Owner, 8 Dec 2026: the YouTube video must start playing where the quote is. `topic_transcript_link.start_seconds`
(#2550) holds the second. Issues: [#2727](https://github.com/getcommunityone/open-navigator/issues/2727) (pickers and
cards), [#2725](https://github.com/getcommunityone/open-navigator/issues/2725) (Open Publica captions),
[#2726](https://github.com/getcommunityone/open-navigator/issues/2726) (fetching captions for quoted videos).

## What was wrong

No quote picker in `api/routes/topics.py` selected `start_seconds`, so the API returned it null for every quote on
2026-12-09 (0 of 51 national map quotes), and two home cards never read it.

## Picker rule

Quality ranking stays first (stance tier, then the stance round-robin). Among equally ranked candidates a quote with a
start time comes first, before recency. A timed quote never beats a better-ranked untimed one. The chronological meeting
list (`sort=newest`) is not reordered.

## Audit: every quote card path

| Path | Source of the second | Starts at the quote |
|---|---|---|
| National map state card (`StoryStatesMap`, via `topicStateQuotes`) | `/topics/{id}/states` `newest[].start_seconds` | yes |
| Home topic cards (`HomeTopicStoryCard`, `HomeCandidateTopicCard`) | same | yes (fixed here; they dropped it) |
| County hover card (`HomeShapeMap`) | `/topics/{id}/meetings?sort=people&limit=1` `start_seconds` | yes (fixed here; it read only a `t=` in the URL) |
| County pager (`CountyMeetingPager`) | `/topics/{t}/meetings-by-place` `start_seconds` | yes |
| Topic meeting list (`TopicMeetingList`) | `/topics/{id}/meetings` `start_seconds` | yes (link carries `t=`) |
| Said-quote card (`SaidQuoteCard`) | `/topics/{id}/meetings` said rows | yes (fixed here; `said_meeting` dropped it) |
| Story dot and county maps (`StoryDotMap`, `StoryCountyMap`) | passage `start_seconds` | yes |
| Data center story (`DataCenters`) | claim `start_seconds` | yes |

A quote starts at its second only where its transcript has timed captions; the rest play from 0:00.

## Measured

Share of quotes returned by `/api/topics/{id}/states` with a start time, 2026-12-09, before and after.

| Scope | Before | After |
|---|---|---|
| National map, data centers (one quote per state, 51) | 0% | 94% |
| National map, topic 100018 | 0% | 96% |
| National map, topic 100010 | 0% | 92% |
| AL, TX, NC, GA, CA, each of the three topics | 0% | 100% |

Before and after is the same data; the change is selecting and ordering by the column. More timed quotes follow from
#2725 and #2726.
