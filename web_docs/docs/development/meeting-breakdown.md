---
title: Share of the meeting, by topic and by speaker
description: What the topic and speaker shares near the top of a meeting page measure, how a topic filters the page, and what is left out.
---

# Share of the meeting, by topic and by speaker

Near the top of a meeting page, one card shows what the meeting was about and who spoke (#5835). It is on
`/meetings/:id` and `/meetings/openpublica/:id`. A part with nothing on record is not drawn, and nothing is estimated.

## By topic

- The shares are Open Publica's: `openpublica.topics[].conversation_percentage` in `GET /api/meeting/{id}`, and `topics`
  in `GET /api/openpublica/meetings/{id}`. We show them as given, largest first, with a link to their page.
- One topic written two ways ("Parks And Recreation", "Parks and Recreation") is one row.
- The topics wrap onto rows, four across on a computer and two on a phone, and nothing scrolls sideways (owner,
  2026-12-31, #5945). The 8 largest show, and "Show all 12 topics" opens the rest. A topic the page is filtered to always
  shows.
- The title names the largest subject. "Procedural" and "Miscellaneous" have a row, but never lead the title.

## By speaker

- Each speaker's share of the timed speaking, from `GET /api/meeting/{id}/turns`. Meetings with captions only have no
  speaker turns, so they have no speaker shares.
- Names show as the record serves them: an official's full name only when the roster confirms it, other names as "First L.".
  Everyone else is one group for each role ("Officials not named"). The transcript's own voice labels are never shown: one
  person can have several.
- A turn is timed to the start of the next one, so a recess is timed as the last words before it. A turn of more than 30
  seconds with under 2 characters a second is silence and isn't counted. Neither is a held-back turn of more than 5 minutes.
  On 31 December 2026, leaving these out brought most meetings to 12 to 15 characters a second, the speed of speech.
- **Time left out for privacy.** The API leaves out whole turns for privacy (a possible minor, someone's own health or personal
  case, and other turns by that person). A turn ends where the next one starts, so the gap between one served turn and the next
  is time left out. A first turn that isn't `T1`, or a last turn that has an end, means the start or end is left out too, for a
  time the record doesn't give.
- With more than 1% left out, or a start or end left out, the title is "Who spoke at this meeting", with no shares, and a line on
  the card says how much is left out. At 1% or less no share can be off by more than a point, and the ⓘ says it. On 31 December
  2026, across 610 recordings, 58% of the time left out was residents speaking and 37% was officials and staff.
- With one row, which is always 100%, no speaker shares show.
- When more than 1 turn in 10 is silence, the times themselves are wrong, and no speaker shares show.
- While the turns load, a grey box holds the part's usual height, so the page moves little when they come.
- The Open Publica page has none: its transcript has voices, with no names or roles.

## A topic filters the page

Pressing a topic sets `?topic=` and pressing it again clears it. The page's decisions and transcripts then show only what
uses the topic's words, with those words marked.

- **The words are the topic's own name.** Open Publica doesn't say which minutes or decisions a topic covers, and our
  decisions have their own list of themes. So "Zoning And Land Use" is looked for as "zoning" or "land use", singular or plural.
  A general word at the end is dropped ("Personnel Matters" is "personnel") unless what is left is too general ("Public Safety"
  stays whole). There is no list of related words: a match is always one the reader can see.
- A line under the topics says what is shown, how many decisions and transcript turns match, and which words were looked
  for, with links to both and a button back to the whole meeting. The counts are the ones in the lists.
- **A word inside another word doesn't count.** "Culture" isn't found in "agriculture", nor "election" in "selection". The only
  joined words that count are rezoning, upzoning and downzoning for "zoning"; stormwater, wastewater and groundwater for
  "water"; and rehousing for "housing".
- "Homelessness" is also found as "homeless". No other word loses its ending: "wellness" isn't "well".
- When the transcript can't be read just now, the line says it isn't available right now, never that we have none.
- When nothing uses the words, the line says we can't show where the topic came up, and the whole meeting stays on the page.
  This is common for topics like "Procedural" or "Community Engagement", which nobody says aloud.
- A link with a topic the meeting doesn't have says so and shows the whole meeting.
- The meeting's result at the top, the money items and the decisions-by-topic chart are always for the whole meeting.
- On the Open Publica page, pressing a topic also opens the transcript.

## Where it is

- `web_app/src/lib/meetingBreakdown.ts`: the shares and their titles.
- `web_app/src/lib/topicWords.ts`: a topic's words and where they stand in a line.
- `web_app/src/components/meeting/MeetingBreakdown.tsx`: the card. `TopicFilter.tsx` beside it holds the topic in effect;
  `MeetingDecisions`, `SpeakerTurnTranscript`, `MeetingPlayer` and `OpenPublicaTranscript` read it.
- Tests: `meetingBreakdown.test.ts`, `topicWords.test.ts` and `web_app/src/pages/MeetingDetail.topic.test.tsx`.
