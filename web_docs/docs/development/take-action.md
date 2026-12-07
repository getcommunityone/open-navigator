---
title: Take action
description: The actions at the end of a story that are counted as key events, starting with Add to calendar and Send to someone on every upcoming meeting (#2305, #2353).
sidebar_label: Take action
---

# Take action

The site's goal is the 23 key events in [Site goal and conversion funnel](./site-goal-conversion-funnel.md) (#2346).
Every action has two versions: one the reader takes for themselves, and the same action sent to someone they're helping,
such as a parent, a partner or a neighbour. This page defines each action, its wording and the event it fires.

## Meetings: Add to calendar and Send to someone (#2353)

Every upcoming item shows both actions: a meeting, a public hearing, a comment deadline, a scheduled bill action or a
nonprofit event. They appear in "What you can do" (`NextStepsPanel`) and on a story's Coming up screen (`UpcomingPanel`).
The component is `web_app/src/components/actions/MeetingActions.tsx`. The wording comes from
`web_app/src/utils/actionScripts.ts`, and the events from `web_app/src/utils/meetingActionEvents.ts`.

| Control | What it does | Event |
| --- | --- | --- |
| Add to calendar → Google Calendar | Opens Google's add-event page, prefilled | `add_<kind>` |
| Add to calendar → Apple or Outlook | Downloads a one-event `.ics` file | `add_<kind>` |
| Send to someone (opening it) | Shows the ways to send | `select_content`, `content_type=action_open`, `item_id=meeting` (funnel step 3) |
| Text it | Opens the phone's messages app with the message filled in. The reader picks who. | `share_<kind>` with `method=text`, and `send_text` with `content_type=<kind>` |
| Voice message script → Copy the script | A script to read aloud or leave as a voicemail | `share_<kind>`, `method=voice_script` |
| Copy the message | Copies the text message | `share_<kind>`, `method=copy` |
| Share… | The device's share sheet, where the browser has one | `share_<kind>`, `method=native` (only when the share went through) |

`<kind>` comes from `meetingConversion(kind)`. A meeting is `local_gov_meeting`, a hearing is `public_hearing`, a deadline
is `comment_deadline`, a bill action is `state_bill_action` and an event is `nonprofit_event`. An event counts as
`local_shelter_meeting` only when its host is on the served shelter list (#2285). That link lands with the shelter action,
so until then every event counts as a nonprofit event. Conferences (`add_conference`, `share_conference`) come with the
conference list's own actions.

### The words

Every value comes from the upcoming record: title (or body, or kind), date, time when recorded, location, place and the
source link. A missing field is left out, never filled in.

- **Text message:** the name, the date and time, the place, why it is listed, and the link. Why it is listed follows the
  record. Where an agenda or notice names the topic, it says "It's about data centers." Where the place only discussed
  the topic before and the agenda isn't posted yet, it says "Data centers came up here before; the agenda isn't posted yet."
- **Voice script:** the same facts in speech, with no link to read out: "Hi, it's me. I wanted to let you know there's a
  meeting where data centers could come up on Mon, Dec 7, 2026, at Madison County, MS…"
- **Calendar:** a timed event at the recorded clock time, in the meeting's local time. No end time is recorded, so none is
  invented: the event starts and ends at the same time. With no recorded time, it is an all-day event. A tentative date is
  marked `STATUS:TENTATIVE`.

### Privacy

Nothing is sent from the site. The reader's own phone, calendar or clipboard does the sending. We never ask for, see or
store a phone number or a message, and events carry only short codes (`cleanParams` in `analytics.ts`).

## Still to come under #2305

- **Contact your official:** call or email at the official contact in `contact_official`, with a call script, plus the
  on-behalf version (`call_representative`, `email_representative`, `share_representative`).
- **Contact a shelter:** from the served shelter and housing resources (`contact_shelter`, `share_shelter`).
- **Health centers:** #2306 (`call_health_center`, `share_health_center`).
