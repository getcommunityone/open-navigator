---
title: Topic unit readings
description: How the unit readings built for the Alabama data center map carry over to six more topics, what "for" and "against" mean on each, the gates that keep a guess off a map, and where Alabama stands.
---

# Topic unit readings

Issue: [#3025](https://github.com/getcommunityone/open-navigator/issues/3025). It extends
[Data center unit readings](./data-center-unit-readings.md) ([#3006](https://github.com/getcommunityone/open-navigator/issues/3006))
to the other six topics on the topic bar, for Alabama first.

## What it is

A topic's state map answers two questions and keeps them apart: at how many meetings the topic came up, and what the
public said about it. Both come from one paid reading. Each meeting is cut into units (a comment, a speaker turn, or a
passage), and Jev, a classifier that returns probabilities and never text, answers four questions about each unit: who
is speaking, which side they take, whether they ask a real question, and whether the unit is about the topic at all.

The data center page describes the units, the 0.8 rule, the evidence a public comment needs, and what is held back.
All of that is the same here. This page covers what differs by topic.

## The topics, and what a side means

"Who is speaking" and "do they ask a question" are asked in the same words for every topic. The side and the on-topic
questions are written per topic (`llm.typesafe.unit_reading.TOPICS`). A side is one action per topic, so "for" and
"against" always point the same way. Someone who describes a problem, or asks for something else, has no side.

| Topic | For | Against | Not a side |
| --- | --- | --- | --- |
| Data centers | A project approved, allowed, funded or built | Stopped, denied, paused or more tightly restricted | Concerns with no ask |
| Short-term rentals | Rentals allowed, a permit approved, fewer limits | Denied, capped, banned or more tightly restricted | Concerns with no ask |
| Flock and license plate readers | Readers bought, kept or expanded | Removed, not bought, not renewed or paused | Asking only for limits on the data |
| Homelessness and shelters | A shelter, housing or services funded, opened, kept, or a site approved | One stopped, denied, moved elsewhere or cut | Asking for enforcement, a camping ban or a camp cleared |
| Traffic safety | A street safety measure installed, adopted or enforced | A measure stopped, removed or not adopted | Describing a danger with no ask |
| Access to health care | A health service funded, opened, kept or expanded | One stopped, denied, closed or not funded | Describing a problem getting care |
| Jobs and workforce | A jobs or workforce measure funded or approved, or a project backed for its jobs | A measure stopped, cut or not funded | Doubts about promised jobs |

The map says the same thing in "How to read this map", from `web_app/src/components/stance/unitReadingTopics.ts`. A
test holds that list, the questions and the scope seed to the same topics.

Each topic's questions have their own version. A reading and a gate row carry it, so rewording one topic's question
means reading that topic's units again and measuring its gate again. Data center questions are untouched: their
version is still `45fdf0908d16`, and their stored readings are still used.

## Which recordings are read

The seed `unit_reading_scope` lists the topics and states the builder covers (six topics, Alabama). For those:

- `int_topic_reading__topic` builds each topic's word pattern from the keywords in `curated_topics`.
- `int_topic_reading__passage` takes the recordings the keyword match already links to the topic
  (`topic_transcript_link`), from YouTube and Open Publica, and cuts the stretch around each keyword: three minutes of
  timed captions, or 2,500 characters where the captions have no times.
- `python -m ingestion.meetings.reading_units --state AL --topic <slug>` cuts the units from those passages and decides
  what is held back.

Data centers keep their own passages and word list. Their meeting, unit and place tables are now a selection from the
shared ones, and were checked row for row against the tables built before the change.

The same words can be a unit of two topics. A unit's id starts with its topic for every topic but data centers, whose
ids keep their first form because paid readings point at them.

## The gates

Two gates decide what a reading may say. Both are measured against labelled units, per topic, question version and
model, and stored in the seed `unit_reading_gate`.

| Gate | Asked of | Passes when | If it fails |
| --- | --- | --- | --- |
| Kind gate (#3006) | A unit kind's role, and its side | Role: Jev agreed on 85% of at least 5 compared units. Side: 85% of at least 3, with no for/against swap | That kind's role is unknown, or its side is unclear |
| Topic gate, speech units (#3025) | The on-topic answers of comments, turns and summary bullets, added up | Jev agreed on 85% of at least 20 compared units | No comment is counted for the topic, and no speech unit confirms a meeting |
| Topic gate, windows (#3025) | The on-topic answers of windows | Jev agreed on 85% of at least 10 compared windows | No window confirms a meeting: a meeting counts only when a speech unit confirms it |

The topic gate is new. "Data center" rarely means anything else, but "jobs", "health" and "shelter" turn up in many
meetings that are not about the topic, so the count of meetings rests on the on-topic answer.

Windows are measured apart from the rest. A window is a passage around one of the topic's words with no speaker, and
most meetings are confirmed by a window alone (in Alabama: 66 of 88 for health care, 171 of 216 for jobs). The first
sample held only five windows per topic, too few to prove that count, so 30 more were labelled per topic and windows
have to pass on their own labels.

An answer below its gate is not used. It confirms nothing, and a meeting that has one is never called "not the topic":
it stays unclear. When neither group passes, no unit of the topic is established, the API answers `available: false`
and the map keeps what it drew before.

### The labels

For each topic, 60 units were drawn at random across the five kinds (seed `seed3025`) and labelled from the text alone
before any Jev call for that topic. **The labels were made by an AI and have not been reviewed by a person**
(`labels_reviewed = false` in the seed). A person's review is
[#3026](https://github.com/getcommunityone/open-navigator/issues/3026).

The first pass put each unit's text on one line, and long units were only partly seen. Before any Jev call, every unit
longer than 2,000 characters was labelled again from its full text by a labeller that did not see the first labels.
Between 1 and 7 labelled units changed per topic.

The 30 more windows per topic (seed `seed3025w`; 10 for license plate readers, which has only 15 windows, and 30 for
data centers too) were drawn after the reading. The draw did not look at Jev's answers, the labeller did not see them,
and the windows rule was written down before the labels came back. Each window was labelled yes, no or unsure for
"is this about the topic", nothing else.

The label files hold caption text and names as spoken. They stay on the machine that made them and are never
committed.

## Alabama, 10 December 2026

Read from the local warehouse after the units were built. The counts change when the tables are rebuilt.

| Topic | Recordings with the topic's words | Read | Held back | Units |
| --- | --- | --- | --- | --- |
| Flock and license plate readers | 45 | 42 | 3 | 131 |
| Short-term rentals | 241 | 189 | 52 | 1,305 |
| Access to health care | 366 | 282 | 84 | 437 |
| Homelessness and shelters | 528 | 475 | 53 | 917 |
| Traffic safety | 607 | 554 | 53 | 894 |
| Jobs and workforce | 1,092 | 955 | 137 | 1,424 |

Why recordings are held back:

- **Another state's recording filed under Alabama:** 215 across the six topics (short-term rentals 8, homelessness 34,
  traffic safety 33, health care 72, jobs 68). Most are one channel: a Jackson County in another state, filed under
  Jackson County, Alabama. The wrong attribution is its own bug
  ([#3008](https://github.com/getcommunityone/open-navigator/issues/3008)).
- **No item on the topic:** 40 short-term rental and 2 license plate reader recordings only used the words.
- **School boards and student events:** 47. **Not a meeting** (a recap, a news conference): 35. **A second copy of a
  meeting already read:** 43.

### The reading

The six topics were read on 10 December 2026 with the owner's yes for that run: 4,710 units, none failed, 4,071,194
input tokens, **$0.171** (Jev `jev-1.14.0`, $0.042 per million input tokens, under the $0.50 cap). Data centers were
not read again.

### The gates, as measured

On-topic answers, Jev agreed with the labels on:

| Topic | Speech units (needs 85% of 20) | Windows (needs 85% of 10) |
| --- | --- | --- |
| Data centers | 43 of 43 | 28 of 28 |
| Short-term rentals | 47 of 47 | 27 of 27 |
| Flock and license plate readers | 43 of 43 | 11 of 11 |
| Homelessness and shelters | 24 of 24 | 18 of 19 (95%) |
| Traffic safety | 37 of 37 | 20 of 21 (95%) |
| Access to health care | 33 of 33 | 13 of 13 |
| Jobs and workforce | 36 of 36 | 23 of 23 |

Every topic passes both, so its meetings are counted. The two misses are windows Jev called on topic and the label did
not. A unit where Jev's answer fell between 0.2 and 0.8, or the label was unsure, is not compared: for health care
that left 13 of 35 labelled windows compared.

Who spoke, and which side, on comments (one comment from the comment splitter, the kind most public comments come from):

| Topic | Role (needs 85% of 5) | Side (needs 85% of 3, no swap) | Sides on the map |
| --- | --- | --- | --- |
| Short-term rentals | 16 of 16 | 12 of 12 | Yes |
| Flock and license plate readers | 17 of 17 | 16 of 18 (89%) | Yes |
| Traffic safety | 18 of 19 (95%) | 8 of 9 (89%) | Yes |
| Homelessness and shelters | 14 of 14 | 10 of 12 (83%) | No: below 85% |
| Access to health care | 12 of 12 | 4 of 5 (80%) | No: below 85% |
| Jobs and workforce | 14 of 14 | None compared | No: not measured |

No for/against swap was found on any topic. Where the side gate did not pass, public comments are still counted, with
no side. Other kinds: a speaker turn in an Open Publica transcript passes its role gate for short-term rentals,
license plate readers (and its side gate, 4 of 4), homelessness and jobs. Of the six, a YouTube speaker turn passes
its role gate for health care only (13 of 14). Where a kind's role gate did not pass, its units count as passages with
no known speaker.

### What the maps now count

| Topic | Meetings read | Topic came up | Not the topic | Unclear | Places | Counties | Public comments | For | Against | Asked a question | No side or unclear |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Flock and license plate readers | 42 | 31 | 0 | 11 | 10 | 7 | 22 | 0 | 12 | 1 | 9 |
| Short-term rentals | 189 | 122 | 8 | 59 | 14 | 9 | 43 | 5 | 15 | 2 | 21 |
| Access to health care | 282 | 88 | 46 | 148 | 23 | 19 | 2 | Not published | Not published | 0 | 2 |
| Homelessness and shelters | 475 | 177 | 73 | 225 | 24 | 15 | 7 | Not published | Not published | 1 | 6 |
| Traffic safety | 554 | 325 | 24 | 205 | 47 | 27 | 18 | 13 | 0 | 2 | 3 |
| Jobs and workforce | 955 | 216 | 391 | 348 | 41 | 28 | 4 | Not published | Not published | 1 | 3 |

How to read it:

- **Unclear is large on purpose.** A meeting is unclear when no unit reached 0.8 and not every unit was at 0.2 or
  less. It is left out of the count, never guessed.
- **Most meetings are confirmed by a window alone**: license plate readers 7 of 31, short-term rentals 67 of 122,
  health care 66 of 88, homelessness 124 of 177, traffic safety 209 of 325, jobs 171 of 216. That is why windows have
  their own gate.
- **Few public comments on three topics.** Health care, homelessness and jobs come up mostly in reports and votes, and
  in recordings whose captions name no speaker, so the public and the body cannot be told apart there.
- One homelessness, one traffic safety and one jobs meeting are confirmed but could not be placed in a county.
- Data center tables were compared row for row with the copies kept before this work after every rebuild: 146
  meetings, 477 units and 20 places, no difference.

Units held back as possibly a minor's words, never sent and never counted: license plate readers 1, health care 22,
homelessness 54, traffic safety 61, short-term rentals 73, jobs 187. Of these, 164 are windows: until the review of
this work a window was the one unit kind that skipped the check, and none had been sent.

## The period on the map

Since 10 December 2026 ([#3036](https://github.com/getcommunityone/open-navigator/issues/3036), the owner's ask) a map
drawn from the unit readings counts a period, by the day of the meeting. One switch on the map sets it:

| Switch | `?window=` | Meetings counted |
| --- | --- | --- |
| Past 3 months (the default) | absent, or `quarter` | Dated in the past 92 days |
| Past year | `year` | Dated in the past 366 days |
| All time | `all` | Every meeting read, including one whose date is not known |

The days are the ones the home cards use (`/api/lenses`). The map's title, the counts line beside it and the API
response all name the period shown; all time is left unsaid. A period with no place to draw widens to the next one and
says so ("Nothing in the past 3 months — showing the past year."), as the home cards do
([#1877](https://github.com/getcommunityone/open-navigator/issues/1877)). The switch is then pressed on the period
that is drawn, not the one asked for, and the empty period is struck through and can't be pressed. The switch shows
with the Comments layer; a locations layer is not dated.

A period counts as empty when it has no place to draw, so a period whose only meetings match no county widens too.
Where no period has a place to draw, or the request fails, the page keeps the older map from the earlier tables. That
map counts all time, has no switch and names no period.

Why a period: before 2024 about half of Alabama's meetings on six of the seven topics are LocalView text with no
timestamps, which the comment splitter can't read ([#2996](https://github.com/getcommunityone/open-navigator/issues/2996)),
so the all-time count mixes years where a public comment can be found with years where it can't. Every recording dated
in the past 3 months is timed.

Alabama on 10 December 2026, meetings where the topic came up and public comments, by period:

| Topic | Past 3 months | Past year | All time |
| --- | --- | --- | --- |
| Traffic safety | 17 meetings, 1 comment | 75, 7 | 325, 18 |
| Homelessness and shelters | 13, 0 | 48, 4 | 177, 7 |
| Short-term rentals | 12, 3 | 33, 27 | 122, 43 |
| License plate readers | 11, 19 | 20, 22 | 31, 22 |
| Jobs and workforce | 8, 0 | 46, 2 | 216, 4 |
| Data centers | 7, 1 | 37, 101 | 46, 101 |
| Access to health care | 7, 0 | 17, 0 | 88, 2 |

A count for a period is a size, not a trend: nothing here says a topic is rising or falling
([Trend measures](./trend-measures.md)). A meeting with no known date is in "All time" only. In Alabama that is 599 of
the 2,571 topic and meeting rows, most of them LocalView recordings.

The recent months are thin for a second reason, which the period does not fix: we hold a transcript for 159 of
Alabama's YouTube recordings dated since 10 September 2026 and 152 of its Open Publica meetings. Of the topic and
meeting pairs in those transcripts that say a topic's words, 27 are not yet in `topic_transcript_link` (it was built
before they were loaded) and so are not on the maps.

## How to run it

```bash
# 1. Build the passages and the units for a topic. Free. Nothing is deleted: an older unit is marked not current.
dbt seed --select unit_reading_scope
dbt run --select int_topic_reading__topic int_topic_reading__passage
python -m ingestion.meetings.reading_units --state AL --topic short-term-rentals --dry-run
python -m ingestion.meetings.reading_units --state AL --topic short-term-rentals

# 2. Read them. Paid. Always dry-run first: it prints the units and a token estimate.
python -m llm.typesafe.unit_reading --state AL --topic short-term-rentals --dry-run
python -m llm.typesafe.unit_reading --state AL --topic short-term-rentals --max-usd 0.25

# 3. Compare the labelled units with the labels, add the topic's rows to the gate seed, and build the marts by name.
dbt seed --select unit_reading_gate
dbt run --select stg_meeting_reading__meeting stg_meeting_reading__unit stg_jev__meeting_unit_reading \
  int_topic_reading__meeting topic_unit_reading topic_place_reading \
  int_data_center_reading__meeting data_center_unit_reading data_center_place_reading
```

`--max-usd` is a hard cap for the whole stage: it includes what every topic has already spent. A unit already read with
the same words and the same question version is never sent again.

**A paid run needs the owner's yes for that run.** A new topic, another state, or a reworded question is a new paid
run. To add a topic: add its questions to `TOPICS`, its words for the map to `unitReadingTopics.ts`, and its row to
`unit_reading_scope`; label a sample before the first Jev call; add its gate rows after it.

## Where it lives

| Layer | Name | Grain |
| --- | --- | --- |
| Seed | `unit_reading_scope` | One row per topic and state the builder covers |
| Seed | `unit_reading_gate` | One row per topic, unit kind, question version and model |
| Intermediate | `int_topic_reading__topic` | One row per scoped topic: its word pattern |
| Intermediate | `int_topic_reading__passage` | One row per topic, recording and passage. Holds the words; never served |
| Intermediate | `int_topic_reading__meeting` | One row per topic and meeting: did the topic come up, and where it counts |
| Gold | `topic_unit_reading` | One row per unit of a read meeting: what it counts as. No words, no names |
| Gold | `topic_place_reading` | One row per topic, state and place, or `unplaced`. The all-time numbers. A topic and state is here only once its units were read and its topic gate passed |
| Gold | `topic_meeting_reading` | One row per topic and meeting read (#3036): its date, its place, whether the topic came up, and its comment counts. No words, no names. The map's numbers for a period are sums of these rows |
| API | `GET /api/topics/{topic_slug}/unit-readings?state=&window=` | The topic's totals for the state and the period, the unplaced meetings, and one row per place. `window` is `quarter` (the default), `year` or `all`; the response says which, and its first day (`since`) |

The bronze tables are the data center page's, with a `topic_slug` on every row. `topic_place_reading` and
`topic_meeting_reading` count Open Publica meetings, so they are published to the local `public` schema for the API
and are empty in the Neon build, like `data_center_place_reading`.

The API reads `topic_meeting_reading` for every period. dbt test `assert_topic_meeting_reading_adds_up_to_places`
holds its sums to `topic_place_reading` count for count, so `window=all` is the place table's number. `available` in
the response says whether the topic has unit readings in the state at any time; a period with no meeting answers with
zero counts and no places, and is never taken for a state the readings don't cover. The map asks this route for every
topic, data centers included. `GET /api/data-centers/unit-readings` is unchanged and counts all time.

## Decisions

- **One set of models for every topic.** The data center tables select from the shared ones, so a rule changed in one
  place changes every topic's map, and the data center numbers are checked against the earlier tables after each
  rebuild.
- **A side is one action.** On homelessness, "for" is a shelter, housing or service. A resident who asks for a camp to
  be cleared has no side on that, so the map never adds people who want opposite things into one colour.
- **Comments with no clear side stay in the total**, as on the data center map.
- **A window gets the minor check too.** A passage with no speaker turns is sent whole, so a child's age, grade or
  school anywhere in it holds it back, as for a comment or a turn. An adult who mentions a school is held back with
  it, which is the safe side of the rule. None of Alabama's 69 data center windows is affected.
- **A topic that fails its topic gate shows nothing from these readings.** Showing a count of meetings from an
  on-topic answer that disagrees with the labels would be a guess.
- **Windows pass on their own labels.** Added up with the other kinds, five windows per topic would have ridden on
  the comments' agreement while confirming most of the meetings.
- **A topic that is cut into units but not read keeps its earlier map.** Without this, every one of its meetings
  would be "unclear" and the map would go blank until the reading ran.
- **The past 3 months first (owner, 10 December 2026).** The map opens on the period where every recording is timed.
  The reader widens it; the map never widens silently, and it never shows an all-time count under a period's label.
- **A period is a sum of meetings, checked against the all-time table.** One meeting-grain table serves every period,
  so there is no second set of counting rules to drift from the first.
- **The topic bar's words, not new ones.** A topic's recordings are the ones its curated keywords already link. A
  recording that discusses the topic without those words is not found.

## Not done yet

- The labels are AI-made and not reviewed. A person's review replaces the gate rows
  ([#3026](https://github.com/getcommunityone/open-navigator/issues/3026)).
- The story's headline and overview paragraph still read the older tables, so they can disagree with the map beside
  them (health care: 176 meetings in the headline, 88 on the map)
  ([#3030](https://github.com/getcommunityone/open-navigator/issues/3030)).
- Sides are not published for homelessness, health care or jobs. More labelled public comments with a side are needed
  to measure them.
- Sampling, labelling and scoring are still done with scratch scripts
  ([#3027](https://github.com/getcommunityone/open-navigator/issues/3027)).
- Passages cut from captions with no times keep caption notes such as "[5 SECOND PAUSE]" in the text
  ([#3028](https://github.com/getcommunityone/open-navigator/issues/3028)).
- Only Alabama is in the scope seed.
- Everything the data center page lists as not done applies here too: officials' votes are not read.
