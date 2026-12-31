---
title: How officials voted
description: Where the votes by name on a town's Government tab come from, what we show and what we leave out.
sidebar_label: Officials' votes
---

# How officials voted

A town's **Government** tab has a block called "How your officials voted" (#5632). It lists recorded votes on our topics,
split votes first, with each member under Yes or No.

## What we show

- The result and the count, such as "Passed 4–2".
- Each member's own vote, where the government's record gives it. Members who abstained, recused themselves or were absent
  are listed on their own line.
- The recorded action when it isn't an approval. A Yes on an item that was tabled was a vote to table it.
- Links to our page for the meeting, when one recording is certain, and to the record itself.

Every official is shown the same way, in the record's order. There is no total, score, grade or rank for anyone, and the
block carries the neutral line. Yes and No use the vote colours, never the colours for sides on a topic.

## The short card

Home and a town's front page show the first two votes of the same list, with a link to the rest (#5633,
`web_app/src/components/place/VotesCard.tsx`). The card and the tab use one request, so they always give the same number of
votes. A town whose votes we don't hold has no card.

## Where the votes come from

| Source | What the record gives | Table |
|---|---|---|
| Legistar, a platform many governments publish on | each member's vote on each item | `bronze.bronze_platform_meeting.votes_json` |
| Tuscaloosa City Council's meeting synopsis, written by the City Clerk | who was present, the line "All votes are unanimous unless otherwise indicated", and who voted no | `bronze.bronze_meeting_roll_call_item`, `bronze.bronze_meeting_roll_call` |
| Mountain Brook City Council's minutes, scanned pictures of each page | each vote written out: "Ayes:", "Nays:" and "Abstained:", one member per line | the same two tables |

On 30 December 2026, before Mountain Brook, that was 22,533 votes in 121 places, from January 2025 on. 112 of the places have votes on our topics.
Every other place says "We don't have a record of how each official voted yet."

Two sources are left out. Open Publica's dates aren't reliable enough to place a vote. Our own reads of recordings hold
counts, not names.

## Reading a clerk's record

`ingestion.meetings.clerk_record` reads the text with rules and no model:

- A member is recorded as voting yes only when the record lists them as present and says the vote was unanimous, or names
  everyone who voted no.
- A member who left the room gets no vote after that. One who came in late gets none before that.
- A motion that was denied, with no word on who voted which way, names no one.
- A form the rules don't know names no one. The result still shows.
- The Mayor is left out unless the record names the Mayor's vote.

Run it again after new records are saved. It only adds or refreshes its own rows:

```bash
python -m ingestion.meetings.clerk_record --dry-run
python -m ingestion.meetings.clerk_record
```

## Reading a council's minutes

`ingestion.meetings.minutes_votes` (#5826) reads minutes that write each vote out by name. It opens the government's own
CivicPlus Agenda Center list, then each set of minutes it hasn't read, one at a time and three seconds apart. A scanned
file is read with Tesseract on this machine: free, and no model. The text is kept in
`bronze.bronze_meeting_document_text`.

A scan is misread now and then ("S—0" for "5-0", "IIT" for "III"), so:

- A name counts only when its last name is one the minutes list as present, and it is kept as that list prints it.
- The names must add up to the count the minutes state. When no count can be read, every council member present must be
  named. Otherwise the vote keeps its result and names no one.
- Two members with the same last name: the minutes are not read.
- A vote to go into a closed session, or to take an ordinance up at once, is left out.
- A consent agenda is one vote, titled with its resolution numbers.

```bash
python -m ingestion.meetings.minutes_votes --jurisdiction-id mountain_brook_0151696 --state AL \
    --page https://www.mtnbrook.org/AgendaCenter --since 2026-01-01 --dry-run
```

Mountain Brook had posted four sets of 2026 minutes by 30 December 2026: January 12 and 26, February 9 and 23. Later
meetings have an agenda and no minutes yet. The minutes were compared by eye with what was read: nine votes, one of them
split (January 26, 4–1).

When a rule changes, raise `READER_VERSION`. Staging then uses the newest reading of each record.

## Tables

| Table | One row per | Keys |
|---|---|---|
| `public.meeting_roll_call_item` | recorded vote | `roll_call_item_id`; `jurisdiction_id` to `jurisdictions` |
| `public.meeting_roll_call` | vote and official | (`roll_call_item_id`, `official_name`) |
| `public.meeting_roll_call_topic` | vote and topic | (`roll_call_item_id`, `topic_id`) |

Build them after the reader, from `dbt_project/` so the public views are published too:

```bash
cd dbt_project
python -m hosting.dbt_guard -- build --select stg_meeting_roll_call__item stg_platform_meeting__vote int_platform_meeting__roll_call meeting_roll_call_item meeting_roll_call meeting_roll_call_topic
```

## The route

`GET /api/places/{jurisdiction_id}/official-votes?topic=<slug>&limit=<1 to 100>`

- `topics`: each topic with votes here, how many, and how many were split. Topics with pages of their own come first.
- `items`: split votes first, then newest. `names_known` is false when the record gives only the result; `yes`, `no` and
  `members` are then empty.

## Privacy and safety

- Officials acting in their role are public record, so their names and votes are shown.
- Titles pass the same step as a place's decisions: no house numbers, and residents' names as "First L."
- The names of a property's owners and petitioners stay in `bronze` and are cut from the title.
- Items with explicit or violent words, or about a child or student, are left out (`not_for_a_general_audience_regex`).

## What this can't tell you

The records cover some places and some dates. A missing vote is a gap in what we hold, not a sign that no one voted. Don't
use these rows to say how often an official votes one way.
