---
title: "What happens next: topics a source was never built for show not tracked, not 0"
description: "A card whose mart has no row for the topic shows a dash and 'Not tracked for this topic yet', never 0."
tags: [data-stories, home, api]
---

# What happens next: not tracked, not 0 (#2633)

- `GET /api/topics/{topic}/outcomes`: each step's `available` is now false when its mart has no row at all for the topic (public and actions: `topic_meeting_lean`; bills and linked_bills: `topic_legislation_bill`; next: `topic_upcoming` or the bills). A covered topic with a true 0 in a place stays `available: true, count: 0`. Data centers read their own lean mart and are always covered there.
- Home cards (Coming up, Votes, State bills) show "—" and "Not tracked for this topic yet." when their source does not cover the topic. State bills read the outcomes bills step, so bills a topic does have still show where its upcoming list was never built.
- News is unchanged: the news route has no coverage flag, so a topic with no tagged news still shows 0. Follow-up: #2674.
- Data follow-ups: #2672 (topic_upcoming for all 67 topics), #2673 (bill matching for uncovered topics), #2674 (news tagging and a coverage flag).
