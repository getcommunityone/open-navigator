---
title: Meetings page
description: The page at /meetings, what its two lists hold, how each is counted, and what its filters mean (#5596).
sidebar_label: Meetings page
---

# Meetings page

29 December 2026. Issue: [#5596](https://github.com/getcommunityone/open-navigator/issues/5596).

`/meetings` answers two questions for one state, or for all of them: which public meetings are coming up, and what did past
meetings decide? The footer links to it, and it is in the sitemap. The order and the folded filter come from the Claude
mockup (version 67). The mockup's row of states is a picker here, because we list 50 and more.

## The address

| Part | Values | Without it |
| --- | --- | --- |
| `state` | Two letters | The state of the reader's saved town, which is then put in the address. With no saved town, all states |
| `scope` | `national` | Set when a reader asks for all states, so a saved town doesn't send them back |
| `topic` | One of the 18 themes, by its slug in `meeting_topic_link` | All topics |
| `body` | A `body_type`, such as `council` | Anyone |
| `when` | `30d` or `year` | All dates |
| `split` | `1` | Every vote |

The lists are by state. When the address also names a town (`&city=`), a line says they show the whole state.

## Coming up

- `GET /api/meetings/upcoming?state=&limit=&offset=` reads `public.upcoming_meeting` from today on. The page shows five, and
  **Show more** adds ten.
- **A town's total is the number on its Meetings tab.** Both use the same condition and the same order (`COMING` and
  `IN_ORDER` in `api/routes/town_upcoming_meetings.py`), and `tests/test_api_meetings_page_5596.py` counts both.
- The total counts every entry on the calendars, as the town's page does. The list leaves out the few that are no meeting
  (offices closed, a news release, a test entry), so it can end a little before the total.
- On one day, each place shows its first meeting before any place shows its second, so one busy city doesn't fill the list.
- We hold no page for a coming meeting, so its title is plain words. **View the agenda** or **View the meeting notice** opens
  the government's own page. A time shows only when the notice gives one.
- A canceled meeting stays, marked **Canceled**. The rule is `CANCELED` in `town_upcoming_meetings.py`, which the town's page and
  Home's sample read too: "Canceled" in any spelling, or "Notice of Cancellation".

Home's short sample of coming meetings (#5566) had this address first. It is now at `GET /api/meetings/next`, with the
same answer.

## Past meetings

`GET /api/meetings` has three new filters. A caller that sends none of them gets what it got before.

| Filter | What it keeps |
| --- | --- |
| `has_decisions` | Meetings with at least one decision that can lead the card: the same meetings, and the same total, as `decided` on Home. A recording nobody has read is left out |
| `split_vote` | Meetings with a decision that has at least one No vote. The card leads with that decision |
| `since` | Meetings held on that day or later |

- **With a topic, the card leads with a decision on that topic,** so the topic on the card is the one that was picked. The
  theme comes from the decision's own wording (`api/decision_themes.py`, the same rules as `llm.policy_questions`, and a test
  compares them). `meeting_topic_link` is built later than the decisions are read, so it misses the newest meetings.
- **The number in the heading** is the number of meetings the filters leave.
- **The number of decisions on a card** is the number the meeting's own page lists. `meeting_browse.decision_count` is worked out
  earlier and can be lower, so with `has_decisions` the API counts `event_decision` itself.
- **The vote is said as it is recorded.** Both sides: "4–3 vote". One side only: "5 No votes on record". None: "No vote count
  on record".
- Every result has the same color. The word says what happened.
- **Who met** can miss a very new meeting: `meeting_body_type` is also built later.

## What it doesn't replace

`/search?types=meetings` still searches every recorded meeting, read or not, and the page ends with a link to it. The town's
Meetings tab and the pages of a single meeting are unchanged.
