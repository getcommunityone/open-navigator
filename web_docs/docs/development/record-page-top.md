---
title: The top of a decision's and a meeting's page
description: One component opens both pages with the meeting's picture, the town, the result and its vote, then Watch, Save, Share and Follow (#5569).
sidebar_label: Decision and meeting page top
---

# The top of a decision's and a meeting's page

29 December 2026, [#5569](https://github.com/getcommunityone/open-navigator/issues/5569). All three prototypes open a
decision with its picture, its result and what to do next. Ours opened with text, and had no Save, Share or Follow and no
way on to the town or the meeting.

`web_app/src/components/record/RecordTop.tsx` draws the top of `/decisions/:id`, `/meetings/:id`, `/meetings/video/:id`
and `/meetings/openpublica/:id`. Everything that was on those pages is still there, further down; a test lists the
sections in order (`DecisionDetail.test.tsx`, `MeetingDetail.test.tsx`).

## What it shows

| Part | Where it comes from | When it is missing |
|---|---|---|
| Picture | A still from the meeting's recording, else the town's photo with its credit | Plain teal |
| Topic | The decision's topic; a meeting's only when more than half of its decisions share it | Left out |
| Town, which opens the town's page | `jurisdiction_id`, checked the way the meeting cards check it (`api/record_place.py`) | The place in plain words, and no Follow |
| Body and date, which open the meeting | `event_meeting_id` | A meeting's own page has them in its title |
| Result and vote | The record's own word; the vote when at least one was counted | "Outcome: not recorded", "No vote count recorded"; one side only: "8 yes votes recorded" |
| A meeting's result | Every decision listed on the page, counted once by result | "No decisions on record from this meeting" |
| Watch | Plays in the page, from the moment when we know it | "Watch the full recording" |

- **Save** keeps the page in the reader's one list ([Saved decisions](./saved-decisions.md)).
- **Share** gives our own page's address, without the reader's `?t=`.
- **Follow** says "Turns on its weekly email" beside the button, before the press.

A decision's page then links the whole meeting and lists its other decisions. A meeting's page lists all of its decisions,
each with its result, and ends with the town's other latest meetings.

## The video, beside the words

30 December 2026, [#5678](https://github.com/getcommunityone/open-navigator/issues/5678). The summary used to sit between
the video and the transcript, so a reader who pressed a line of the transcript could not see the video jump.

- **On a computer** the video stays in view on the left, with **Summary** and **Transcript** tabs beside it. **On a
  phone** the video stays at the top of the screen and the tabs sit under it.
- The page opens on the summary. A link to `#transcript`, or to a moment (`?t=`), opens on the transcript, and both land
  on the video with the words next to it.
- The list follows the line being spoken by scrolling itself, never the page (`web_app/src/hooks/useFollowRow.ts`). When
  the reader scrolls the list, it waits eight seconds before it follows the video again.
- A page that gives the player no summary (a decision, a bill, an Open Publica meeting) shows the transcript beside the
  video with no tabs. All of them use `web_app/src/components/MeetingPlayer.tsx`.

## The town, and the vote further down

- **A body that names another government is not the town's.** When a record names no place, its town comes from the
  meeting's link. On 29 December 2026, 423 decisions had a link that contradicted the body's own name: a city council
  linked to its county, or a county board linked to a city. Those get no town and no Follow (`record_place`,
  `_another_government`).
- **The town brings its state.** 1,466 decisions held no state of their own and said only "Mission". They now say
  "Mission, Texas", from the same row that names the town.
- **The vote section says the same result as the top.** It gives the record's own word, never "Passed" worked out from the
  counts: a motion to deny can carry 5–0. A side the record leaves out is said to be missing, never shown as 0, and
  "unanimous" needs a recorded 0.

## A recording nobody has read yet

`/meetings/video/:id` opens a recording with no analysed page. On 29 December 2026 the meeting lists held 55,185 of
them, and 51,659 opened as "Meeting recording" with no town and no day. `GET /api/meeting/by-video/{id}` now gives the title, day and town
the meeting lists already hold (`recent_transcribed_meeting`, `place_transcribed_meeting`), so the page and its card say the
same. The day is left out when the title gives one: 7,406 of the 9,258 recent titles do, sometimes a day earlier than the
recording's own date.

## Back, and the links to parts of the page

"On this page" links go through the router and replace the current entry. A jump to the transcript is no step in the
reader's history, so Back still returns to the page they came from.

## The moment, and the words spoken

`GET /api/decision/{id}` serves `clip_start_seconds`, the start `decision_clip` holds. On 29 December 2026 we compared 60
clips that have a transcript with the page's own search (`findItemStart`, which was checked by hand in #5367). It found 12
of them. It agreed with the clip within 4 seconds in 6. In the other 6 the clip was wrong by 5 to 40 minutes. So
`itemMoment` uses the search first, and the clip only when at least three of the item's own words are heard around it. Of the
48 clips the search didn't find, that kept 24 and dropped 24.

"What was said at" that moment quotes about 45 words of the machine transcript, and says it is one. It shows only when:

- `decision_clip` holds the decision. That table never holds a school meeting or a moment about a child.
- The moment passed the check above.
- The words, and the decision, hold no removed address, no "my name is" or "I live", no street number, nothing about
  children or students, and no full name we can't place: half-shortened, called up ("Ms. Jane Example") or given after a
  greeting (`mayQuote` in `components/record/momentWords.ts`). An official's introduction is lost with it.

Some recordings have rolling captions, which send each line again a hundredth of a second later with the next one added.
`captionWords` gives each line once there, and leaves every other transcript as it is.

Otherwise nothing is quoted, and the reader has the Watch button and the source link. The words under the player that Watch
opens follow the same last rule. Few decisions qualify today: 329 clips have a timed transcript, and
118 of them can be quoted. We read all 118 on 29 December 2026.
