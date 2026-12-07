---
title: Take action
sidebar_label: Take action
description: The actions at the end of every story and on each help listing, the scripts sent for someone else, and what each one reports.
---

# Take action (#2305)

Every action ends in a conversion (owner, 2026-12-07). Many readers act for a parent, a partner or a friend, so each
action can also be sent to someone else. Every action uses real records only. When a record is missing a field, that
action is hidden. The site never fills in a value it doesn't have.

## Where it shows

- **At the end of every story**, at the top of "What you can do" (`NextStepsPanel`).
- **On a drilled map**, under the "United States › State" bar (`MapDrillBar`), for that state.
- **On each help listing** on a place page ("Get help here", `GetHelpHere`).

## The actions

| Action | From | For yourself | For someone else |
|---|---|---|---|
| Go to the next meeting | The first item in `GET /api/topics/{topic}/upcoming` with a date and a name | "Add to calendar" (an `.ics` file), "Google Calendar", "Agenda and details" | A text, a voice-message script, or the text copied |
| Call a shelter or a health center | `GET /api/homeless-resources` listings with a phone number | The phone number (`tel:`) and a call script with what to confirm before going | A text, a voice-message script, or the text copied |
| Add to your phone | The browser's install prompt (the `vite-plugin-pwa` manifest in `vite.config.ts`) | "Add to your phone". On an iPhone, the Share → Add to Home Screen steps | Not offered |

A meeting with no time is an all-day calendar event. One with a time starts then and runs for an hour, in the
reader's own time zone.

## The scripts

`web_app/src/utils/actionScripts.ts` builds every script from the record's own fields. The code is pure and tested:

- `meetingText`: kind, topic, title, body, place, date and time, plus the agenda link.
- `meetingVoiceScript`: the same facts in words to read aloud, with no link. It says anyone can go and speak during
  public comment.
- `helpText` and `helpVoiceScript`: the name, phone and city. A domestic violence shelter's address is withheld by the
  record, and the scripts never include it.
- `helpCallScript`: what to confirm on the call. For a shelter, room tonight and what to bring. For a health center,
  new patients, uninsured or sliding fee, and what to bring.

## Privacy

- A text opens the phone's own messages app with the words filled in and **no number**. The reader picks who it goes
  to, and the site never sees it.
- Nothing is sent automatically and nothing the reader types is stored.
- Analytics get only the event name, topic, state and how the action was sent (`method`). They never get a number, a
  name or the message (see [Analytics events](./analytics-events.md)).

## Elected officials: not yet

The served officials tables (`person_government`, `contact_official`) have no phone numbers or emails today. Only
some have a website. "Call your official" waits for official contact data. Until then, the story's
"Governments" links lead to each government's own page.
