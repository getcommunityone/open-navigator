---
title: Roll-call votes
description: How officials' votes on an item are read from clerk minutes and spoken roll calls, by code rules with no paid model.
sidebar_label: Roll-call votes
---

# Roll-call votes

Owner issue: [#3299](https://github.com/getcommunityone/open-navigator/issues/3299) (follow-up from #3285).

## Why

The owner wants each vote for and against tied to the officials who cast it. Many councils vote on an electronic board,
so the transcript says only "item 43 passes" and the names are on screen. Who voted how is in the clerk's minutes. Where
a council votes aloud, the transcript has the roll call itself.

## The parser (`ingestion.meetings.roll_call`)

It uses code rules only, with no paid model (owner: "rules, then a Jev gate").

- **Minutes, labelled lists.** `AYES: Councilors Adams, Baker and Clark. NAYS: Williams. ABSENT: None.` It reads labels
  such as ayes, yeas, in favor, nays, noes, opposed, abstain, absent, excused and recused, with or without a count
  ("Yeas (3):"). Names are split on commas, semicolons, "and" and line breaks. "None", "-0-" and similar add nobody.
- **Minutes, one name per line.** `Councilmember Adams ........ Aye`, `Baker: Yes`, `Council Member Clark   No`.
- **Spoken roll calls.** A clerk calls a title and a name and the member answers, either inside one caption turn
  ("Councilor Williams? No.") or as a call turn followed by an answer turn. An answer that isn't a vote ("I'm not sure
  yet") is not counted.

**It errs toward missing a vote rather than inventing one.**

- A list label counts only where a record starts one: at the start of a line or after a sentence ends. "voted in favor:"
  inside prose is not a list.
- A list ends at its sentence's full stop, or at a line break, unless the line ends with a comma or "and". The full stop
  of an honorific or an initial ("Mr. Park", "J. Smith", "Lee, Jr.") doesn't end it, and a suffix stays with its name.
- Agenda and attendance words (Motion, Public Comment, Item, Present and others) are never read as a name.
- A spoken answer counts only when it closes the call ("Councilor Lee? No.") or is the whole next turn ("Yes."). "Mayor
  Smith, yes we can" and "No, I disagree with that" are not votes.
- A name read with two different votes is dropped, because the record contradicts itself.

Each vote is one row: the official's name as printed, without the title words in front ("Councilor Williams" becomes
"Williams"), and the vote, which is one of `yes`, `no`, `abstain`, `absent` or `recused`. A name listed twice counts
once. `matches_tally()` checks a parsed roll call against the tally the record states, so a roll call that doesn't add
up can be held back.

Officials acting in their role are public record (AGENTS.md, Privacy), so their names and votes may be stored and shown.

## Where the rows land

`bronze.bronze_meeting_roll_call`, written by `write_roll_call()`:

| Column | Type | Notes |
| --- | --- | --- |
| `meeting_key` | text | `meeting_reading.video_id` or `meeting_openpublica` key |
| `item_key` | text | the item id in that meeting |
| `official_name` | text | as printed, without the title |
| `vote` | text | `yes`, `no`, `abstain`, `absent`, `recused` |
| `basis` | text | `minutes_list`, `minutes_line`, `spoken_inline`, `spoken_turns` |
| `source_url` | text | the minutes or the recording |
| `fetched_at` | timestamptz | when the minutes were read |

The primary key is (`meeting_key`, `item_key`, `official_name`).

## Still to do

- Find the minutes for each Alabama 2026 meeting with a data center vote, on the government's own site or meeting
  platform, under the AGENTS.md scraping rules.
- A known-answer test on Birmingham's real Item 43 minutes (8–1, Councilor Williams no). Today's test uses that result
  with placeholder names for the other eight.
- The public mart `meeting_roll_call` (PK `(meeting_key, item_key, official_name)`, FK to `meeting_reading` or
  `meeting_openpublica`), and feeding `votes[]` and `members_opposed` in the question-readings API.
