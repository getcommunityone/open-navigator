---
title: Site goal and conversion funnel
description: The site's goal is its Google Analytics key events, read as a funnel from a visit to an action taken for yourself or for someone else (#2346).
sidebar_label: Site goal and conversion funnel
---

# Site goal and conversion funnel

**Decision (owner, 7 December 2026):** the site succeeds when people act. Success is measured by the 23 Google Analytics key events
in [Analytics events and conversions](./analytics-events.md), read as a conversion funnel. Each key event is an action someone
takes for themselves, or the same action sent on behalf of someone else.

**Update (owner, 16 December 2026, #4121):** the main conversions are donations and the town newsletter. The site now sends 7
key events. The actions below are codes: they reach Google Analytics as `take_action` or `share_action`, with the code in
`content_type`. The full list is in [Analytics events and conversions](./analytics-events.md).

## The actions

**Meetings: add to calendar, or send to someone (14)**

| Add to calendar | Send to someone | Which meetings |
| --- | --- | --- |
| `add_local_gov_meeting` | `share_local_gov_meeting` | City, county and school board meetings |
| `add_local_shelter_meeting` | `share_local_shelter_meeting` | Events held by a shelter or housing organization |
| `add_public_hearing` | `share_public_hearing` | Public hearings |
| `add_comment_deadline` | `share_comment_deadline` | Public comment deadlines |
| `add_state_bill_action` | `share_state_bill_action` | Scheduled state bill actions, such as committee hearings |
| `add_nonprofit_event` | `share_nonprofit_event` | Other nonprofit events |
| `add_conference` | `share_conference` | Conferences on the topic |

**Contacting help (7)**

| For yourself | Send to someone |
| --- | --- |
| `call_representative`, `email_representative` | `share_representative` |
| `contact_shelter` | `share_shelter` |
| `call_health_center` | `share_health_center` |

**Other (3)**

- `add_to_home_screen`: someone adds the site to their phone.
- `add_ai_assistant`: someone copies the steps to add our MCP server to their AI assistant (#2307). It can fire only
  once the hosted address is live, because the button is hidden until then.
- `send_text`: fires for every text sent from any action, with `content_type` saying what it was about. It is not a key event
  (#4121) and overlaps `share_action`, so the two are never added together.

## The funnel

Built in GA4 under **Explore → Funnel exploration**, as an open funnel counted by session.

| Step | What counts |
| --- | --- |
| 1. Visit | `session_start` |
| 2. Reach a topic or a place | `page_view` on `/stories/*`, `/jurisdiction/*` or a home page scoped to a place; or `select_content` with `content_type` `story_start` or `story_from_map` |
| 3. Open an action | `select_content` with `content_type=action_open`, `item_id` = `meeting`, `representative`, `shelter` or `health_center` |
| 4. Convert | any key event |

`send_text` sits beside the funnel as its own count of texts sent. It is never a step and never added to `share_action`.
Break step 4 down by event name and `content_type` to see which actions people take, and by `method` to see how on-behalf actions
are sent.

## One main action per record page (#4210, #4252)

Each record page ends in one "What you can do" block, from the record's own fields. **One action leads**: it comes first and is
the only filled button. At most two others sit beside it, outlined. On a phone the main action is also in a bar at the bottom
of the screen until the reader reaches the block, so it never takes scrolling to find.

| Page | Main action | Beside it | When the record lacks what it needs |
| --- | --- | --- | --- |
| Meeting still ahead | Add to calendar | Contact an official, get the weekly email | No date or no link: contact an official |
| Past meeting, decision, ordinance, local bill | Contact an official of the city or town | Get the weekly email | No contact on record: the weekly email leads. A county or school board: only the weekly email, when its id is known |
| Governing body | Contact an official | Get the weekly email | As above |
| State bill | Find your state legislators (Plural's finder, by address) | | No state on the bill: nothing |
| Question, topic, Compare communities with one topic open | Follow the topic | | Not a curated topic: nothing |
| A place picked on Compare communities | Get the weekly email | | |
| Cause | Find nonprofits with that cause in their record | | |
| Nonprofit, and the nonprofit a grant went to | Give, through Every.org | | No valid tax number, a company, or giving switched off: nothing |
| Person | Call, or email when there is no phone | The other one, then follow | No contact: follow |

A past meeting never offers a calendar entry, and the officials shown are never a county's or a school board's, because we hold
contacts by city and town only. An official's first contact shows at once; two more open on request.

**The map's meeting pop-up** keeps its three buttons (#3399). Each opens a page whose bar carries the main action.

## Where we start

On 7 December 2026 only `add_to_home_screen` fires. The other 22 events have names but no buttons yet, so step 4 reads
close to zero until these land:

1. **#2305**: add to calendar and send to someone for meetings, hearings, deadlines and bill actions (14 events), and
   representatives and shelters.
2. **Official contacts for representatives.** The governing-body roster lists members but no official phone or email,
   so `call_representative` and `email_representative` need an official-contacts source first.
3. **#2306**: health centers (`call_health_center`, `share_health_center`).

## What this changes for design

A page is judged by whether a visitor can reach a key event from it. Homepage design reviews (#2116) score each screen
on the path to an action: is there a real meeting to add or send, an official to contact, or help to call, within reach?
General UX scores still matter, as the means to that end.
