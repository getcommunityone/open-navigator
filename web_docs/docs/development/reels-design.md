---
title: Reels
description: Short clips of public meetings, one decision at a time, with Save, Follow the town, or skip.
---

# Reels

Issues [#5431](https://github.com/getcommunityone/open-navigator/issues/5431) (the page, asked for by the owner on
26 December 2026) and [#5432](https://github.com/getcommunityone/open-navigator/issues/5432) (the clips it plays).

## What a reel is

- One decision a public body made, played from the recording at the moment it was discussed.
- The start and end come from the meeting's AI read, which marks where each decision is discussed
  (`stg_decision_media_anchor`). A clip is 15 to 60 seconds: a longer discussion stops at a minute.
- No recorded window, no reel. Nothing is estimated.
- YouTube's own player plays it with `start` and `end`. No video is downloaded or re-hosted, and nothing covers the player.

Before #5432 the page built each clip from a topic mention plus a whole transcript, and almost none qualified: 0 of the 96
newest topic meetings on 28 December 2026.

## Where the clips come from

| Layer | Name | What it holds |
|---|---|---|
| dbt mart | `decision_clip` | One row per decision with a playable window. Primary key `event_decision_id`; foreign keys to `event_meeting` and `jurisdictions` |
| dbt mart | `decision_clip_topic` | The topics of a clip, one row per clip and topic. Foreign keys to `decision_clip` and `civicsearch_topic` |
| API | `GET /api/reels` | The list the page reads |

`decision_clip` keeps the decision's own words (`headline`, `outcome`) and its counted vote (`vote_yes`, `vote_no`, empty when
the record gives no count). `clip_end_seconds` is where the page stops playing. `meeting_clip_number` counts a meeting's
clips in order, so the feed can show one clip from each meeting before a second from any.

### `GET /api/reels`

| Parameter | Meaning |
|---|---|
| `limit` | 1 to 60, 12 by default |
| `offset` | Clips to skip |
| `topic` | A topic's slug or id. An unknown topic is a 404 |
| `place` | A government's `jurisdiction_id`, the same id a place follow uses. A place with no clips returns an empty list |

Each item has `event_decision_id`, `event_meeting_id`, `video_id`, `start_seconds`, `end_seconds`, `headline`, `outcome`,
`vote_yes`, `vote_no`, `jurisdiction_id`, `jurisdiction_name`, `state_code`, `state`, `body_name` and `meeting_date`. The
answer also gives `total` and repeats `topic` and `place`, so a label on the page can match the filter.

With no topic and no place, the order is each meeting's first clip, newest meeting first, then each meeting's second clip.
With a topic or a place, it is newest meeting first.

## What is left out

- **School meetings.** A school board, a school district, a body or meeting type that says school, and any recording
  marked as showing students at an event. A student may be on video.
- **Decisions about young people.** A decision whose headline, outcome or statement has a word for a child or young
  person (student, youth, children, a high school, a day care, scouts and the like), and any other decision at the same
  second of that video. A council may be recognising a student, and we can't tell from the words, so the clip is left
  out. "School" alone and "minor" stay: a school zone or a minor subdivision is not a child.
- **Recordings that aren't a meeting of a public body.**
- **A repeat of the same moment.** Two decisions that share a video and a start second make one clip.
- **Unsafe words.** A clip whose headline, outcome, body or place name matches `api/content_safety.py` is left out of the
  list and of `total`.
- **Private names.** Headlines and outcomes pass through the serve-time name filter (`api/privacy_redaction.py`).
  [#5471](https://github.com/getcommunityone/open-navigator/issues/5471) covers a gap in that filter: a full name after
  "Presentation by" isn't shortened yet.

The video is the government's public recording, shown as the record shows it.

## Controls

One row above the video holds the decision's outcome (with its vote, when the record counts one), **Save** and
**Follow [town]** ([#5475](https://github.com/getcommunityone/open-navigator/issues/5475)). When a long outcome meets a
long town name, the two buttons go on a second line so neither is cut.

| Gesture | Button | Effect |
|---|---|---|
| Swipe right | Follow [town], above the video | Follows the clip's town (its weekly email turns on); signed out, asks to sign in. The button keeps the reader on the clip; the swipe moves on. A clip with no town on record has no Follow. A town already followed reads "Following [town]" |
| | Save, above the video | Keeps the decision on this device, with no account: [Saved decisions](./saved-decisions.md) |
| Swipe left | X | Skips the clip for this visit |
| Swipe up / down | Down arrow button, arrow keys | Next clip (the button and swipe up), previous clip (swipe down) |

A swipe starts above or below the video, not on the player.

**For you** is the whole list. **Following** is the clips of the towns and topics the reader follows.

## Known limits (local warehouse, 28 December 2026)

- **2,325 clips from 709 meetings in 15 places and 7 states.** Only meetings whose AI read marked the decision's place in
  the recording can be clipped. 232 clips are from 2026; most are from 2017 to 2022.
- **Every clip has a town** (local warehouse, 2026-12-29, after
  [#5470](https://github.com/getcommunityone/open-navigator/issues/5470)): 190 of the 2,325 clips, all from Atlanta and
  Tuscaloosa, had none. A meeting's link comes from `event_meeting_jurisdiction`, rebuilt each night right after
  `event_meeting`. `decision_clip` is rebuilt by hand.
- **Few clips have a topic:** 147 of 2,325. [#5469](https://github.com/getcommunityone/open-navigator/issues/5469).
- **A vote count on about a quarter:** 624 clips have both a yes and a no count. The rest show the outcome alone.
- **Following shows each followed town's or topic's 12 newest clips.** It doesn't load more yet.
- How it works is in the account menu on phones, so the bottom bar holds five items.
