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
| Topic gate (#3025) | The topic's on-topic answers, all kinds added up | Jev agreed on 85% of at least 20 compared units | No meeting and no comment is counted for the topic. The API answers `available: false` and the map keeps what it drew before |

The topic gate is new. "Data center" rarely means anything else, but "jobs", "health" and "shelter" turn up in many
meetings that are not about the topic, so the count of meetings rests on the on-topic answer. It is the same question
whatever the unit kind, so its agreement is added up over the kinds. Data centers pass it with 47 of 47.

### The labels

For each topic, 60 units were drawn at random across the five kinds (seed `seed3025`) and labelled from the text alone
before any Jev call for that topic. **The labels were made by an AI and have not been reviewed by a person**
(`labels_reviewed = false` in the seed).

The first pass put each unit's text on one line, and long units were only partly seen. Before any Jev call, every unit
longer than 2,000 characters was labelled again from its full text by a labeller that did not see the first labels.
Between 1 and 7 labelled units changed per topic. The label files hold caption text and names as spoken. They stay on
the machine that made them and are never committed.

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

**No unit of these six topics has been read yet.** A topic with no reading has no row in `topic_place_reading`, so
the API answers `available: false` and each of the six maps draws what it drew before. A dry run on 10 December 2026
found 4,710 units to read, about 3.78 million input tokens, an estimated $0.16. Reading them is a paid run and waits
for the owner's yes. When it has run, the measured gates and the counts go in this section.

Units held back as possibly a minor's words, never sent and never counted: license plate readers 1, health care 22,
homelessness 54, traffic safety 61, short-term rentals 73, jobs 187. Of these, 164 are windows: until the review of
this work a window was the one unit kind that skipped the check, and none had been sent.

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
| Gold | `topic_place_reading` | One row per topic, state and place, or `unplaced`. The map's numbers. A topic and state is here only once its units were read and its topic gate passed |
| API | `GET /api/topics/{topic_slug}/unit-readings?state=` | The topic's totals for the state, the unplaced meetings, and one row per place |

The bronze tables are the data center page's, with a `topic_slug` on every row. `topic_place_reading` counts Open
Publica meetings, so it is published to the local `public` schema for the API and is empty in the Neon build, like
`data_center_place_reading`. `GET /api/data-centers/unit-readings` is unchanged.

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
- **A topic that is cut into units but not read keeps its earlier map.** Without this, every one of its meetings
  would be "unclear" and the map would go blank until the reading ran.
- **The topic bar's words, not new ones.** A topic's recordings are the ones its curated keywords already link. A
  recording that discusses the topic without those words is not found.

## Not done yet

- The six topics are not read, so their gates are not measured and their maps have not changed.
- The labels are AI-made and not reviewed. A person's review replaces the gate rows.
- Passages cut from captions with no times keep caption notes such as "[5 SECOND PAUSE]" in the text.
- Only Alabama is in the scope seed.
- Everything the data center page lists as not done applies here too: officials' votes are not read, and the rest of
  each topic's story still reads the older tables.
