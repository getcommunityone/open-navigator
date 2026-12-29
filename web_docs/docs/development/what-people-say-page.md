---
title: What people are talking about
description: The page at /what-people-say, which numbers and quotes it shows, where each comes from, and what it leaves out (#5567).
sidebar_label: What people are talking about
---

# What people are talking about

29 December 2026. Issue: [#5567](https://github.com/getcommunityone/open-navigator/issues/5567).

The owner's three mockups each have a page of what speakers said on a topic. Ours is `/what-people-say`. It opens from the
heading of Home's quotes, the footer and the account menu, and it is in the sitemap.

## The address

`/what-people-say?topic=<slug>&state=<code>`. Both are optional: without them the page shows data centers in every state.
Every word on the page is built from these two, so the words always match what is picked. The page counts by state. If the
address also names a town (`&city=`), a line says the numbers are for the whole state, and the town goes on to the next
topic. The account menu brings the place that is in the address of the page before.

## What is on it

| Part | What it shows | Where it comes from |
|---|---|---|
| Counts | Speakers, meetings and local governments | Data centers: `GET /api/data-centers/comment-metrics`. Other topics: `GET /api/topics/{slug}/question-readings?window=all` |
| What people bring up | Subjects, by number of speakers. Press one to list its meetings, with a link to hear one speaker | `comment-metrics`, then `GET /api/data-centers/comment-meetings` |
| Companies they name | The same, for companies | The same two |
| Which side speakers took | For each question: meetings with speakers only for, on both sides, and only against | `question-readings`, `sides_by_question` |
| In their own words | Quotes by question, the two sides next to each other | `GET /api/meeting-quotes` |

What people bring up and the companies they name are there for data centers only. The other topics have no such sorting yet,
and the page says so.

## Rules

- **One source for each number.** Home's heading, the data center story and this page read the same `comment-metrics`
  answer. The Maps page and this page read the same `question-readings` answer. Tests check that the pages print the same
  numbers. A subject's list of meetings counts with the same filter as its bar, and a test checks that too.
- **The counts for other topics are smaller by design.** They are the public speakers who took a side on one question, and
  the line under the count names the question.
- **Two totals for data centers.** The line at the top is 2026 only, from the captions of our own recordings. The sides
  chart is every meeting we have read, of any year, and some that Open Publica read, so the two give different numbers of
  meetings. The page says so under the chart.
- **The chart's first question is the one the top line counts**, so on the other topics both give the same meetings.
- **Subjects are named without a complaint** the matched words don't prove
  ([names](data-center-comment-level.md#what-the-page-calls-each-subject)).
- **Meetings, not opinion.** The sides chart counts meetings. "Only for" means every public speaker who took a side on that
  question was for it. The page says it isn't a poll, and never says what a place thinks.
- **No bar under 20 meetings.** The counts are shown alone.
- **Both sides, always.** The two sides have equal columns. When we hold quotes from one side only, the other column says
  so.
- **Quotes follow Home's rules** ([What people say at meetings, on Home](top-navigation-decision.md)): public speakers only,
  never named, the strictest name filter, no unsafe words, and only a recording that opens at the quote. Within a side they
  are newest first, one from each meeting before a second from any.
- **A meeting where a child may have spoken** is in the counts. The list of meetings never links to that moment.
- **Report a mistake** is under every quote. It sends the quote's id, and a reader can say the quote is on the wrong
  side ([Reader reports](reader-reports.md)).
- **Colours** are the site's green and red for the two sides, swapped on questions that ask for a limit, as on the Maps
  page. The words beside them say which side is which.

## Not built

- **A filter for officials, staff and the public.** Quotes from officials can hold a resident's shortened name, and no
  served column says which ones do. Until one does, the page shows public speakers only.
- **A chart of the people speakers name.** `comment-metrics` serves public figures too; the page shows companies only.
- **Towns.** The place list has states.
- **What people bring up on other topics.** It needs a sorted list of subjects for each topic.

## Code

`web_app/src/pages/WhatPeopleSay.tsx`, `web_app/src/components/say/`, `api/routes/meeting_quotes.py`,
`api/routes/data_center_drill.py`, `api/routes/topic_question_readings.py`. Tests: `tests/test_api_what_people_say_5567.py`,
`web_app/src/pages/WhatPeopleSay.test.tsx`, `web_app/src/components/say/sayWords.test.ts`.
