---
title: Shared topic tables
description: Which tables hold the same thing for every main topic, which data center tables move into them and in what order, and which stay separate because they are only about data centers.
sidebar_label: Shared topic tables
---

# Shared topic tables

Issues: [#6033](https://github.com/getcommunityone/open-navigator/issues/6033) (the plan),
[#6040](https://github.com/getcommunityone/open-navigator/issues/6040) (decisions),
[#6053](https://github.com/getcommunityone/open-navigator/issues/6053) (comments). Owner's question, 1 January 2027: why do
data centers have tables of their own, when every main topic should have the same?

Data centers was the first topic built in depth, so 30 tables start with `data_center_`. The rule from now on: **a table that
would make sense for another topic has a `topic_id` and holds every topic.** Don't add a new `data_center_*` table, or one for
any other single topic, unless the thing itself exists only for that topic (a data center site, a license plate camera).

## What moves, and in what order

| Step | Shared table | Takes over from | Status |
|---|---|---|---|
| 1 | `topic_decision` | `data_center_decision` | Done (#6040). Nothing reads `data_center_decision` any more (#6119) |
| 2 | `topic_upcoming` (exists) | Nothing to build | Hearings on every topic are already here (see below) |
| 3 | `topic_comment` | `data_center_comment` | Done (#6053). `data_center_comment` is now its data center rows |
| 3b | To decide | `data_center_comment_place`, `data_center_public_comment` | Places named in a comment could cover every topic; `data_center_public_comment` stays until then |
| 4 | `meeting_reading_side` and `openpublica_comment_question_side` (both exist) | Nothing to build | Sides are kept per question, not per topic (see below) |
| 5 | `topic_meeting_lean`, `topic_openpublica_comment`, `topic_transcript_link` and `topic_passage`, `topic_document_link` (all exist) | `data_center_meeting_lean`, `_openpublica_comment`, `_meeting_mention`, `_agenda_item` | Planned: the site reads the shared table, then the repeat is retired |
| Later | To decide | `data_center_project` and its tables, `_community_action`, `_community_event`, `_public_record` | Other topics could have these too, but nothing loads them yet |

**Stays separate:** `data_center_site` and its tables, `data_center_employment` and `data_center_job_source`. They describe
buildings and jobs that only this topic has, as `alpr_camera` and `homeless_resource` do for theirs.

Each step first keeps the old table's name and columns as a selection from the shared one, so the API and the site don't
change. Then the readers move to the shared table, and the old one can go.

## Which old tables can go

On 2 January 2027 the owner said yes to deleting six data center tables once nothing uses them. A table goes only when its rows
are in the shared one. Counted that day on the local warehouse, data center rows only:

| Old table | Old | In the shared table too | What is left to do |
|---|---|---|---|
| `data_center_decision` | 732 | 732 | Nothing reads it (#6119). Delete it |
| `data_center_comment` | 2,601 | 2,601 | Move its readers |
| `data_center_openpublica_comment` | 3,140 | 2,997 | `topic_openpublica_comment` must take comments linked to a data center vote |
| `data_center_meeting_mention` (meetings) | 10,335 | 9,208 | The matching rules differ, and three tables have keys to it |
| `data_center_agenda_item` | 84 | 81 | Its concerns and matched site need a home |
| `data_center_meeting_lean` (meetings) | 2,656 | 0 | `topic_meeting_lean` has no data center rows yet |

## Hearings are already shared

[`topic_upcoming`](topic-upcoming.md) lists upcoming hearings and meetings for every topic, found in posted agendas. In the
15 December 2026 build, 23 topics had a hearing. So there is no `topic_hearing` table.

`data_center_hearing` stays separate because it does another job: it checks a list of reported hearings, which only data centers
have, against each government's own page. The ones that pass go into `topic_upcoming` as `official_notice`. Another topic needs
this only if someone keeps such a list for it. `data_center_hearing_verified` is its served part.

## Who was for and against

There is no `topic_meeting_position` table, and none is planned (#6071). A side needs a question. "For" or "against" means
something for "Should the town limit short-term rentals?", and nothing for a broad topic such as Budget. So sides are kept per
question, for every topic that has one: `meeting_reading_side` from the meetings we read, and
`openpublica_comment_question_side` from Open Publica's comments. `data_center_meeting_position` stays as it is.

## Decisions (`topic_decision`)

One row per topic and decision, from three sources: decisions we read as debated (`event_decision`), items taken up without
debate (`event_uncontested_item`), and votes Open Publica records (`openpublica_meeting_vote`).

- **Which topic.** The headline must name the topic with one of its keywords in the `curated_topics` seed. A topic mentioned
  only in the discussion doesn't count. To change what a topic matches, change its keywords there.
- **Two topics, two rows.** "Solar farm and ADU ordinance" is on both topics' lists. Never add topics together: count
  distinct `decision_id` instead.
- **Left out.** Items only noted, discussed, heard or announced (`is_topic_decision`), school board recordings, and recordings
  that aren't a meeting, such as a news conference or a recap.
- **Counted once.** When we read a meeting's recording ourselves, its Open Publica votes are left out. An item listed both as
  debated and as routine in the same meeting is kept once, as debated.
- **Votes** are shown only when both the yes and the no count are on the record. Otherwise they are empty, never 0.
- **Which way a vote went** (`vote_side`) is filled only for data centers. Approving a solar farm and approving a ban on one are
  both "approved", so each topic needs its own rule first.

Data centers keep the rules they had. On 1 January 2027 the old and the new query were run on the same data: the same 732
rows, with no column different.

**These are counts of what we have read, not trends.** To say a topic is rising, or to compare places, use the share of
recorded meetings ([Trend measures](trend-measures.md)).

**On the site (#6071).** The topic page's Decisions screen and the map's "Decided in" list read this table through
`GET /api/topics/{topic_id}/decisions`. The total "on the topic" is this table's count for the same topic and place, less the
rows a topic's own rules set aside, which are listed as "in passing" instead
([Decisions: on the topic or in passing](../guides/data-stories.md)). A debated decision opens its own page. Any other row opens
our page for its meeting. The site needs `public.topic_decision`, so publish the data before the code that reads it.

## Comments (`topic_comment`)

One row per topic and public comment, from `meeting_comment`, with why the comment counts (`match_basis`):

- **`own_words`:** the comment names the topic with one of its keywords.
- **`same_block`:** it doesn't, but it raises one of the topic's own concerns in a comment period where at least two people, and
  at least a third of those who spoke, name the topic. Speakers often just say "this project".

`same_block` needs a list of the topic's concerns in the `comment_concern_terms` seed, and only data centers have one. Add a list
and the topic gets the rule at the next build. Until then a topic's comments are undercounted in this way, so don't compare
topics with each other by these counts.

School board recordings and recordings that aren't a meeting are left out. The table holds no comment text and no speaker name.
Open Publica's comments are in `topic_openpublica_comment`, so a full count needs both, as `topic_place_comment` does.

On 1 January 2027 the old and the new query gave the same 2,601 data center rows, with no column different.

## Rebuilding

No scheduled job builds these tables yet; build them by name. `data_center_decision` is on the
[protected list](bronze-rebuild-plan-2026-11-30.md), because its inputs can lose rows, so compare row counts before and after.
Build `topic_decision` first, then `data_center_decision` and `data_center_meeting_position` together.
Build `topic_comment` before `data_center_comment`, which is protected too.
