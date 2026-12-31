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

`/what-people-say?topic=<slug>&state=<code>&city=<name>&town=<jurisdiction_id>`. All are optional: without them the page shows
data centers in every state. Every word on the page is built from these, so the words always match what is picked. The
account menu brings the place that is in the address of the page before.

With a town (`city`, and `town` when we know its id) every part of the page is held to that town
([below](#a-towns-page-5831)). A name without an id is looked up the way Home looks it up. When we have no record of the
town, the page shows the whole state and says so. Picking another place in the header drops the town's id.

## A town's page (#5831)

31 December 2026. A reader whose town is Tuscaloosa saw "51 speakers on data centers" from Birmingham, Athens and Baldwin
County. The owner's rule: a town's count may take in the town, its school board and its county, never the whole state.

**The town's governments** come from one lookup, `api/town_governments.py`, whatever is counted:

- the town itself. A place with no government of its own stands for the one that runs it
- its county (`jurisdiction_county`, one county for each place). A city can lie in several, so another county is added when
  the people of a ZIP code (`zip_jurisdiction_overlap`) can only add up if some of the city's residents live there. New York
  City gets its five counties, and Hoover, Alabama its two
- the school boards of the open public schools with an address in the town, the rule of the town's Schools tab

Some records name a place and carry no id: 516 of 2,601 comment rows when this was built. One counts when its state and whole
name are one of these governments' and could mean no other. Where a city and a town share a name, it is the city's. Hoover,
Alabama is counted this way.

| Part | For a town |
|---|---|
| Counts, subjects, companies | `comment-metrics?town_id=<id>` |
| The meetings behind a bar | `comment-meetings?town_id=<id>` |
| Which side speakers took, and the count on other topics | `GET /api/topics/{slug}/town-sides?town_id=<id>` |
| Quotes | `meeting-quotes?town_id=<id>`. School boards' quotes are left out here as everywhere |

- **The page says what it covers**, for example "This page covers Athens, Limestone County and 2 school districts", from the
  answer's own `town.governments`. That a government is named doesn't mean it has a speaker on record.
- **Home's card** ([Home, decisions first](home-decisions-first.md)) reads the same `comment-metrics` answer and opens this page
  on the same town. With no speaker on record there, or until we know, Home has no card.
- **The way out** is "See all of Alabama" under the count, and the place list, which has every state.
- **A small part of a city can be missed.** Where the ZIP codes it shares with another county have enough other people in
  them, nothing proves that the city's residents live there. Birmingham, Alabama is counted without Shelby County. The info
  button beside "This page covers" says so. `place_county` has every county of a city, but only in `gold`, which the API
  doesn't read.
- Other agencies (a water or transit board) aren't linked to a town in our records, so they aren't counted.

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
  meetings. The page says so under the chart. Many towns have speakers in the sides chart and none in the 2026 count. There
  the top line says we have none "from our own recordings in 2026". It says "on record yet" only when both are empty.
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
- **A list of towns to pick from.** The place list has the town in the address and every state. Another town is picked in the
  header.
- **What people bring up on other topics.** It needs a sorted list of subjects for each topic.

## Code

`web_app/src/pages/WhatPeopleSay.tsx`, `web_app/src/components/say/`, `api/routes/meeting_quotes.py`,
`api/routes/data_center_drill.py`, `api/routes/topic_question_readings.py`, `api/town_governments.py`. Tests:
`tests/test_api_what_people_say_5567.py`, `tests/test_api_town_scope_5831.py`, `web_app/src/pages/WhatPeopleSay.test.tsx`,
`web_app/src/pages/WhatPeopleSay.town.test.tsx`, `web_app/src/components/say/sayWords.test.ts`.
