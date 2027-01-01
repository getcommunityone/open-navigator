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
| 1 | `topic_decision` | `data_center_decision` | Done (#6040). `data_center_decision` is now its data center rows |
| 2 | `topic_upcoming` (exists) | Nothing to build | Hearings on every topic are already here (see below) |
| 3 | `topic_comment` | `data_center_comment` | Done (#6053). `data_center_comment` is now its data center rows |
| 3b | To decide | `data_center_comment_place`, `data_center_public_comment` | Places named in a comment could cover every topic; `data_center_public_comment` moves with step 4 |
| 4 | `topic_meeting_position` | `data_center_meeting_position` | Planned, after steps 1 and 3 |
| 5 | `topic_meeting_lean`, `topic_openpublica_comment`, `topic_transcript_link` and `topic_passage`, `topic_document_link` (all exist) | `data_center_meeting_lean`, `_openpublica_comment`, `_meeting_mention`, `_agenda_item` | Planned: the site reads the shared table, then the repeat is retired |
| Later | To decide | `data_center_project` and its tables, `_community_action`, `_community_event`, `_public_record` | Other topics could have these too, but nothing loads them yet |

**Stays separate:** `data_center_site` and its tables, `data_center_employment` and `data_center_job_source`. They describe
buildings and jobs that only this topic has, as `alpr_camera` and `homeless_resource` do for theirs.

Each step keeps the old table's name and columns as a selection from the shared one, so the API and the site don't change. No
warehouse table is deleted without the owner's yes.

## Hearings are already shared

[`topic_upcoming`](topic-upcoming.md) lists upcoming hearings and meetings for every topic, found in posted agendas. In the
15 December 2026 build, 23 topics had a hearing. So there is no `topic_hearing` table.

`data_center_hearing` stays separate because it does another job: it checks a list of reported hearings, which only data centers
have, against each government's own page. The ones that pass go into `topic_upcoming` as `official_notice`. Another topic needs
this only if someone keeps such a list for it. `data_center_hearing_verified` is its served part.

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

**Not on the site yet.** The topic page's own decision list (`/api/topics/{topic}/decisions`) still searches `event_decision`
directly and also lists passing mentions, so its totals differ. It moves to this table before any count from here is shown.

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
