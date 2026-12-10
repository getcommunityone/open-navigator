---
title: Data center unit readings
description: How a state's data center map counts meetings and public comments from a paid reading of each comment, turn and passage, and the rules that keep a guess off the map. First state, Alabama.
---

# Data center unit readings

Issue: [#3006](https://github.com/getcommunityone/open-navigator/issues/3006). First built for Alabama on 10 December 2026.

The same readings for the other six topics on the topic bar, and the gates they share, are on
[Topic unit readings](./topic-unit-readings.md) ([#3025](https://github.com/getcommunityone/open-navigator/issues/3025)).

## What it is

A state's data center map answers two questions, and keeps them apart:

1. **At how many meetings did data centers come up?**
2. **What did the public say about them?** For, against, asked a question, took no side, or not clear.

Both come from one paid reading. Each meeting is cut into **units**: a stretch of speech that is one comment, one
speaker turn, or a passage. Jev (a classifier that returns probabilities only, never text) reads each unit once and
answers four things: who is speaking, which side they take, whether they ask a real question, and whether the unit is
about data center facilities at all.

A reading is stored against the meeting, where the unit starts, and a hash of the exact text sent. It is never stored
against a speaker id. A rebuild that renames speakers can't orphan it, and a unit whose words change is a new unit.

## The rules

These decide what reaches the map. Where a rule isn't met, the map shows unknown or leaves the item out. It never
guesses a speaker, a side, a vote, a governing body or a county.

| Rule | What it does |
| --- | --- |
| **0.8** | A Jev answer below 0.8 is not an answer. The role is then unknown and the side is unclear. Unclear is never shown as neutral. |
| **The gate** | A unit kind's role or side is published only if Jev agreed with the labels on at least 85% of the compared units, with no for/against swap. The numbers are in the seed `unit_reading_gate`. |
| **Public needs evidence** | Jev saying "public" isn't enough. The unit must also start at a self-introduction or a chair's call, or sit inside an opened comment section. Otherwise the role is unknown. |
| **About data centers** | A unit counts only when Jev's on-topic answer is 0.8 or more. A city's own server room, "Windows Server Datacenter" or a records office isn't a data center meeting. |
| **Each meeting once** | A meeting found on YouTube and in Open Publica, or on two YouTube channels of one city, is one meeting. The copies are compared by their wording, within three days of each other. |
| **Each stretch once** | Every unit has one kind, and no two units of a meeting overlap in time. |
| **Held back** | School board meetings, student events, another state's recording filed under ours, and recordings that aren't meetings (recaps, highlights, news conferences) are not read. |
| **Minors** | A unit that may be a minor's words is never sent and never counted. The check reads everything that would be sent (the unit and its context), so an adult who mentions a school is held back too. Since #3025 a window is checked as well; none of Alabama's 69 data center windows is affected. |
| **Unplaced** | A meeting that matches no county is counted for the state, in no place and in no county. |

### The five unit kinds

| Kind | What it is | What it can say |
| --- | --- | --- |
| `comment` | One comment from the comment splitter (YouTube captions, or Open Publica's timed transcript) | Role and side |
| `turn` | A ">>" caption turn in a YouTube transcript | Role only. Side stays unclear |
| `op_speaker_turn` | A turn of one of Open Publica's numbered speakers | Nothing yet: role and side are unknown |
| `window` | A passage with no speaker turns | Presence only: "the meeting discussed this". Never a comment, a speaker, a side or a question |
| `summary_bullet` | A comment line in Open Publica's AI summary | A side, on a line of its own ("reported in Open Publica's AI summary"). Never added to the transcript's public comments |

## The gate, as measured

Sixty units were labelled blind before any Jev call, across the five kinds. **The labels were made by an AI and have
not been reviewed by a person** (`labels_reviewed = false` in the seed). "Compared" counts the units where Jev answered
at 0.8 or more and the label was sure. Side is compared on units labelled as public.

| Kind | Labelled | Role agreed | Side agreed | For/against swaps | Published |
| --- | --- | --- | --- | --- | --- |
| comment | 26 | 20 of 20 | 13 of 13 | 0 | Role and side |
| turn | 12 | 6 of 7 (86%) | none to compare | 0 | Role only |
| op_speaker_turn | 12 | 5 of 6 (83%) | none to compare | 0 | Neither |
| summary_bullet | 5 | 3 of 3 (needs 5) | 3 of 3 | 0 | Side only |
| window | 5 | not asked | not asked | 0 | Presence only |

On 10 December 2026 the 16 labelled units longer than 2,000 characters were labelled again from their full text, by a
labeller that saw neither the first labels nor Jev's answers: the first pass may have seen only the start of a long
unit. Seven units changed a field. One `>>` turn that the first pass called a member of the body is several speakers,
so turns went from 7 of 7 to 6 of 7. No kind crossed the bar either way, and the published tables did not change.

[#3025](https://github.com/getcommunityone/open-navigator/issues/3025) added a gate on the on-topic answer, measured
apart for windows and for the other kinds ([Topic unit readings](./topic-unit-readings.md#the-gates)). Data centers
pass both: 43 of 43 compared on the speech units, and 28 of 28 on windows after 30 more windows were labelled for
on-topic alone on 10 December 2026 (35 labelled windows in the seed). The data center tables did not change.

The samples are small. A person's review of the 60 labels, or a larger labelled set, replaces the seed's rows. The
question version and model the gate was measured for are in the seed. The mart joins a reading to the gate on its own
question version and model, so a reworded question or a new model publishes nothing until it has its own row, and a
test fails if the questions are reworded without a new gate.

## Alabama, 10 December 2026

Read from the local warehouse after the build. The counts change when the tables are rebuilt.

- 146 recordings mentioned a data center. 74 were read: 51 from YouTube and 23 from Open Publica. The rest were held
  back: 28 had no data center item, 21 were another state's, 14 weren't meetings, 7 were a second copy of a meeting
  already read, and 2 were school board meetings.
- Of the 74 read, data centers came up at **46**. At 7, the words meant a server room or software. At 21, it could not
  be confirmed, so they aren't counted.
- **101 public comments**: 72 against, 3 for, 6 asked a question, 20 with no clear side.
- 11 more comments are reported in Open Publica's AI summary (7 against), counted separately.
- One meeting matched no county. It is one of the 21 that could not be confirmed.
- 497 units were read for $0.025.
- 12 units are held back as possibly a minor's words. Seven of them were sent in that first run, before the check
  was widened from the start of a unit to all of it. None was counted as a public comment, and they are not in the
  marts.

## What is not covered

Industrial development boards, utility boards and state bodies are not covered. School boards are left out on
purpose. The map says so in a note.

The readings are only as wide as the recordings we hold. Three Alabama cities with known data center hearings
(Opelika, Prichard and Bessemer) have no recording in the warehouse yet.

## How to run it

```bash
# 1. Build the units for a state. Free. Nothing is deleted: an older unit is marked not current.
python -m ingestion.meetings.reading_units --state AL --dry-run
python -m ingestion.meetings.reading_units --state AL

# 2. Read them. Paid. Always dry-run first: it prints the units and a token estimate.
python -m llm.typesafe.unit_reading --state AL --dry-run
python -m llm.typesafe.unit_reading --state AL --max-usd 0.25

# 3. Build the marts, by name.
dbt seed --select unit_reading_gate
dbt run --select stg_meeting_reading__meeting stg_meeting_reading__unit stg_jev__meeting_unit_reading \
  int_data_center_reading__meeting data_center_unit_reading data_center_place_reading
```

`--max-usd` is a hard cap. It includes what the stage has already spent and counts every attempt as billed, so the run
stops before a batch that could pass it. A unit already read with the same words is never sent again.

**A paid run needs the owner's yes for that run.** Reading another state, or reading Alabama again after rewording a
question, is a new paid run.

## Where it lives

| Layer | Name | Grain |
| --- | --- | --- |
| Bronze | `bronze_meeting_reading_meeting` | One row per meeting and topic, with why it is read or held back |
| Bronze | `bronze_meeting_reading_unit` | One row per unit. Holds the words; never served |
| Bronze | `bronze_meeting_unit_reading_jev` | One row per unit text, question version and model |
| Seed | `unit_reading_gate` | One row per topic, unit kind, question version and model: the agreement with the labels |
| Intermediate | `int_data_center_reading__meeting` | One row per meeting: did data centers come up, and where it counts |
| Gold | `data_center_unit_reading` | One row per unit of a read meeting: what it counts as. No words, no names |
| Gold | `data_center_place_reading` | One row per state and place, or `unplaced`. The map's numbers |
| API | `GET /api/data-centers/unit-readings?state=` | The state's totals, the unplaced meetings, and one row per place |

Since #3025 the intermediate and the two gold tables select the data center rows of the shared models
(`int_topic_reading__meeting`, `topic_unit_reading`, `topic_place_reading`). Their rows did not change.

The two gold tables count Open Publica meetings, so they stay local: `data_center_place_reading` is published to the
local `public` schema for the API and is empty in the Neon build, like `meeting_openpublica`.

A state with no unit readings answers `available: false`, and its map keeps what it drew before.

## Decisions

- **Counts are public comments, not speakers.** One person who speaks twice is two comments. The map's title and
  notes say "public comments".
- **Comments with no clear side are in the total.** The title says "72 of 101 public comments", so a share is never
  taken of the sorted comments alone.
- **A place is matched by its id, or by a name that is exactly one government in the state.** Where the name and the id
  disagree, or most of a YouTube channel's recordings belong to another place, the meeting is unplaced. Example: a
  Houston County Commission recording filed under Midland City.
- **Another state's recording is held back, not moved.** It is not assigned to the other state here. The wrong
  attribution is its own bug ([#3008](https://github.com/getcommunityone/open-navigator/issues/3008)).
- **The map's title uses the unit readings alone.** The years and the top concern come from older tables whose meetings
  include ones these readings leave out, so they are not mixed into it. For the same reason a county click lists its
  towns but not the older meetings list.

- **The units are cut with the version 3 speaker introductions** ([#2967](https://github.com/getcommunityone/open-navigator/issues/2967)).
  Where a speaker says "hi, I'm …" after the chair's call, the call and the comment are two units. With the older
  introductions one Birmingham public comment stays joined to the chair's call (488 units, not 489) and would need a
  new reading. So this work and #2967's extractor go to `main` together.

## Not done yet

- The rest of the Data Center Story still reads the older tables, so its other figures (meetings in the headline,
  speakers counted by hand) don't match the map's, and a county click doesn't list its meetings
  ([#3013](https://github.com/getcommunityone/open-navigator/issues/3013)).
- The older data center tables still count recordings these readings hold back: other governments' recordings
  ([#3008](https://github.com/getcommunityone/open-navigator/issues/3008)), recap and news videos ([#3009](https://github.com/getcommunityone/open-navigator/issues/3009)), a meeting uploaded twice ([#3010](https://github.com/getcommunityone/open-navigator/issues/3010)), two school
  board recordings ([#3011](https://github.com/getcommunityone/open-navigator/issues/3011)) and server-room mentions ([#3012](https://github.com/getcommunityone/open-navigator/issues/3012)).
- The home page's county layer still reads the older counts ([#3018](https://github.com/getcommunityone/open-navigator/issues/3018)).
- Officials' votes are not part of these readings.
- Paid speaker readings made before these units are keyed by a speaker id that changes with the speaker's name
  ([#3015](https://github.com/getcommunityone/open-navigator/issues/3015)). Unit readings are keyed by the words sent, so they don't have that problem.
