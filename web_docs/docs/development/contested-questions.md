---
title: Contested questions
description: When the site calls a topic question contested in a place, from residents divided, residents against the decision, or a split vote, with news and polls as context only.
sidebar_label: Contested questions
---

# Contested questions

Owner issue: [#3401](https://github.com/getcommunityone/open-navigator/issues/3401). It builds on the
[topic questions rule](./topic-questions-rule.md) (#3346).

## Why one signal isn't enough

Until now the page had one signal, "Divided": residents took both sides in one area (#3346). In our reads that almost
never happens. The fights we do record are mostly residents against their government (data center siting, tax
abatements), and split votes are rare (counts dated 2026-12-12 are in the issue).

## The rule

The page calls a question **contested** in an area only on one of three signals from our own meeting reads, and only when
that signal has **at least 3 meetings** in the area (CLAUDE.md "Trends Are Shares"). Below that it says nothing.

| Signal | What it means | Plain words on the page |
| --- | --- | --- |
| `residents_divided` | In one meeting, public speakers took both sides of the question (the #3346 "Divided" rule). | "Residents were split." |
| `residents_vs_decision` | In one meeting, the public speakers on the question leaned one way (more speakers on one side), and the body's outcome on an item of the question's topic went the other way. | "Residents spoke against what the council approved." (or "…for what the council turned down.") |
| `split_vote` | An item of the question's topic got at least one aye and one nay, in a meeting where the question came up. | "The council split on it." |

The plain words say which kind. The proof is behind the ⓘ: the signal, the meetings count and links to those meetings
(`video_ids`).

**News and polls are context only.** They go behind the same ⓘ and never colour the map:

- news stories on the topic in that state, linked;
- national opinion polls, as cited `survey_measure` rows of kind `opinion`, with the publisher, the wording, the date and
  the sample. They are entered only from the publisher's own page.

## Where the counts come from

`gold.topic_question_contest`, with a public view (dbt mart, `dbt_project/models/marts/topic_question_contest.sql`). It
has one row per (`proposition_slug`, `area_level`, `area_id`, `signal`), with `meetings`, `items` and `video_ids`. The
primary key is those four columns, and `proposition_slug` is a foreign key to `topic_question`. The tests are
accepted values for `signal` and `area_level`, the key's uniqueness, and a check that every count equals the number of
meetings listed (`assert_topic_question_contest_counts_match_proof`).

## Decisions (cloud worker 6, 2026-12-15)

- **"The same item".** Pass 2 records sides for each question and votes for each agenda item, with no link between
  them. So `residents_vs_decision` reads "the same item" as an item of the question's topic in the same meeting. It
  also takes the question's "for" side to mean for what the item does. A question worded the other way round (for
  example "limit the cameras" while the item approves cameras) would be read backwards. The per-question evaluation
  below should name any such question so its wording can be changed.
- **Split votes need the question in the meeting.** A split vote on a topic item counts for a question only if a side
  on that question was read in the same meeting. A split vote in a meeting that never touched the question doesn't
  mark it.
- **Areas are `state` and `jurisdiction`, not `county` yet.** `jurisdictions` has no link from a city to its county
  (the maps place towns by point-in-polygon). A county row would hold only county governments, so the mart keys an area
  as `topic_place_reading` does: the government the meeting's recording is attached to. A county level follows once
  there is a city-to-county link.

## Still to do

- The evaluation of each topic and question (counts, dated), from the warehouse after the mart is built.
- The wording changes from that evaluation, in `SIDE_LABELS` and the `pass2_question` seed (new slugs where the text
  changes).
- A known-answer test on one Tuscaloosa abatement item.
- `survey_measure.kind = 'opinion'` and `area_level = 'nation'`, the API field and the page's ⓘ.
