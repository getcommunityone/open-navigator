---
title: Town meeting recordings
description: How town meeting recordings are recognised and counted, and what is still missing to cover the towns that govern by town meeting.
sidebar_label: Town meeting recordings
---

# Town meeting recordings

Owner issue: [#3100](https://github.com/getcommunityone/open-navigator/issues/3100).

Town meetings are the owner's top-priority kind of body (2026-12-10). These are the annual, special and representative
town meetings of mostly New England towns. In the local warehouse on 2026-12-10, `gold.governing_body` had **0** bodies
named as a town meeting, and `bronze.bronze_event_youtube` had **72** videos with "town meeting" in the title (not
counting "town hall"). Their recordings mostly sit on local access channels (Cablecast, Town Hall Streams, the town's own
YouTube or Vimeo).

## Recognising one from its title

`ingestion.meetings.town_meeting.town_meeting_form(title)` uses code rules only:

- `open`: an annual, special, adjourned or plain town meeting, where every voter may attend and vote.
- `representative`: a representative town meeting ("Representative Town Meeting", an upper-case "RTM", "Town Meeting
  Members").
- `None`: anything else.

The rules err toward None, and they check the words next to "town meeting" first:

- **Never a town meeting**, however it is qualified:
  - the room, hall, TV channel or association ("Town Meeting Room", "Town Meeting TV");
  - a warrant review, preview, hearing, briefing or forum about it, or a pre-town-meeting session;
  - a politician's "town meeting" ("Senator Markey Town Meeting", "Rep. Smith's town meeting", "virtual town meeting").
- **A qualified title is one** even when it mentions a venue, a committee report or an official: "Annual Town Meeting at
  Town Hall", "Special Town Meeting - Governor Healey remarks".
- **A bare "town meeting"** counts only when the rest of the title names no other body or event (a town hall, a committee,
  a forum, a hearing, a council or an official): "School Committee - Town Meeting Article 12" is not one.

A title can't prove the form. An "Annual Town Meeting" in a town that has a representative town meeting reads as
`open`, so the seed of town meeting towns decides the form.

To list the bronze YouTube videos the rules tag (read-only, from the local warehouse):

```bash
python -m ingestion.meetings.town_meeting --list --state MA
python -m ingestion.meetings.town_meeting "2025 Annual Town Meeting" "Town Hall Forum"
```

## Still to do

- **The seed of town meeting towns.** One row per `jurisdiction_id`, with `town_meeting_form` (`open` or
  `representative`) and `source_url`. PK `jurisdiction_id`, FK to `jurisdictions`. It must come from a cited public
  source, such as each state's own list of town government forms, never typed from memory.
- **Coverage by state.** Count the towns that govern by town meeting and how many of them have any recording, once the
  seed exists.
- **Discovery.** Find recordings on Cablecast, Town Hall Streams, YouTube and Vimeo under the AGENTS.md scraping rules.
  Load them to bronze with a body name containing "Town Meeting", tagged with `town_meeting_form`.
- **`governing_body`.** Add a town meeting body for each such town (#3092's `body_group = governing`,
  `body_subtype = town_meeting`).
