---
title: Decisions on a meeting's page
description: Where the list "Decisions at this meeting" comes from, how the votes are found, and what is left out.
sidebar_label: Meeting page decisions
---

# Decisions on a meeting's page

A meeting's page lists everything we hold that the meeting decided (#5821). Before, it listed only the decisions people
argued over: the Tuscaloosa Zoning Board of Adjustment decided four cases on December 16, 2026, and the page showed one.

## Where the list comes from

| Order | Table | What it holds | Opens a page |
|---|---|---|---|
| 1 | `event_decision` | decisions people argued over, from our reading of the recording | yes, `/decisions/:id` |
| 2, "Also decided" | `event_uncontested_item` | what passed with little or no debate, from the same reading | no |
| 2, when our reading lists none | `openpublica_meeting_vote` | the outcomes in Open Publica's summary of the same meeting, credited on the page | no |

`GET /api/meeting/{id}` gives the second group as `other_actions` (`api/meeting_actions.py`). The heading's count and the
result line at the top of the page count both groups, so they always agree.

## What is left out

- Items with no result: heard, noted, announced, discussed.
- Approving the minutes or the agenda, and opening or closing the meeting.
- An Open Publica case that is already one of our decisions, matched by its case number. When we hold a decision, an Open
  Publica outcome with no case number is left out too, because we can't tell whether the page already shows it.

## Votes

A count is shown only when a record gives it.

1. Our own reading's count.
2. The count in Open Publica's outcome for the same case, when both agree on the result.
3. Votes heard one by one in the recording (`meeting_vote`, [Votes found in transcripts](./transcript-votes.md)). The
   recording doesn't say which case a vote is for, so votes and cases are paired in order, and only when there are as many
   of one as of the other and every result agrees.

A decision's own page uses the second rule as well, so both pages show the same count. "Unanimous" and "Voice vote" are shown as
words when the record gives no number.

## Reading order in the summary

In "Public Comments & Testimony", what people said comes before the line that says nobody spoke on the other cases. The
line came first, and read as if it were about the whole meeting.
