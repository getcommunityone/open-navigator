---
title: Where it's moving
sidebar_label: Where it's moving
description: How the topic story ranks the places active on a topic in the last weeks, and what each status means.
---

# Where it's moving

**Issue:** [#2182](https://github.com/getcommunityone/open-navigator/issues/2182)

Each topic story has a **Where it's moving** screen, right after the Overview. It lists the places
where the topic came up at a meeting in the last 45 days. The places are ranked by how far things
went, then by the latest meeting.

## Source

The list is built only from our own meetings. It is never copied from another product's list.

- `public.topic_transcript_link`: the topic's keyword links, one per meeting, with a highlighted
  passage (the match evidence) and the recording's link.
- `public.proposition_meeting_reading`: the meeting readings (outcome and public presence) for any of
  the topic's questions.
- API: `GET /api/topics/{topic}/moving?state=&days=&limit=` (`api/routes/topic_moving.py`).

## Statuses, strongest first

| Status | Rule |
|---|---|
| Acted on | A meeting's outcome reading is `adopted`, `adopted_with_changes` or `rejected`. |
| Active debate | The public was heard on both sides at one meeting (`both_heard`), or spoke for it at one meeting and against it at another. |
| Moving | The outcome is `continued`, `referred_or_studied` or `discussed_no_action`. |
| Came up | It matched the topic's keywords, and no reading shows more yet. |

A place takes the strongest status any of its meetings supports. `status_basis` says in words what
that status rests on, with the date, so no status is shown without the reason.

Meeting more often is not counted as debate. The issue first proposed "two or more meetings", but
repeated mentions say nothing about disagreement.

## Scope and privacy

- A state filter limits the list to that state. A city story shows its state, and the screen says so.
- Passages pass through the same redaction as every other served passage (`api/privacy_redaction.py`):
  private speakers are shortened to "First L.".
- An empty window drops the screen, and the story quality report says why.

## Performance

The query reads one topic's meetings from the last 45 days. `topic_transcript_link` is indexed on
`(topic_id, event_date)` (#2201) for that read. Without the index, Postgres read every link row for
the topic: 284 ms for homelessness and 1.6 s for traffic safety. With it, both run in under 10 ms.
