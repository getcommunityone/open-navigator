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
   whether people talked about it more, not only in more places. Not built yet: #2559.

**Never a raw count.** The number of meetings we hold changes with our sources, not with what governments are doing.
On 8 December 2026 the LocalView load (#2500) took our searchable meeting transcripts from 210,668 to 356,702 in one
night. A raw count "rose" for every topic that night, and none of it was news.

## What may still use a count

A plain statement of size is not a trend, and may use the count: "Homelessness came up in 25,474 meetings." So may
lists and rankings of the most-discussed topics. A count must never be compared across periods or places, and must
never be read as a rise.

## Minimums

A share is only shown when both sides rest on enough meetings. Otherwise a single meeting could swing it:

- at least `MIN_RECORDED_MEETINGS` (20) recorded meetings in each period and place (`api/routes/topic_yoy.py`,
  `api/routes/topic_timeline.py`);
- at least `MIN_TOPIC_MEETINGS` (3) meetings on the topic across the two periods.

A row below them is listed as not comparable, never shown as a trend.

## Where each feature stands

| Feature | Measure | Status |
|---|---|---|
| Year over year (`/api/topics/yoy`) | `topic_meeting_year` ÷ `recorded_meeting_year`, last full year vs this year to date | Follows the rule |
| Topic timeline and dumbbell ([story charts](story-charts-timeline-dumbbell.md)) | The same share, per year, state or government | Follows the rule |
| Story captions, "where it is rising" (`/api/topics/{slug}/caption-facts`) | The same share | Follows the rule |
| Trending terms, "rising" ([trending terms](trending-terms-and-hot-words.md)) | Rise in the share of recorded meetings that say the term (`trending_term.share_a`, `share_b`) | Follows the rule |
| Mentions per meeting | Not measured yet; `n_keyword_hits` counts distinct phrases, not mentions | #2559 |

## For new work

Any new trend (a chart, a caption, a ranking by change, an alert) reads `recorded_meeting_year` (or the same
denominator for its grain) and shows the share, or mentions per meeting once #2559 lands. A pull request that compares
raw counts across periods or places is asked to change in review.
