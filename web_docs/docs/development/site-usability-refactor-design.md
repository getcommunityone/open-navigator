---
sidebar_position: 66
title: Home page and data story usability refactor
description: What the owner's December 2026 usability review found on the home page and the data center story, the five rules that fix it, and the order of work (#1673).
---

# Home page and data story usability refactor

**Status:** approved by the owner on December 3, 2026
([#1673](https://github.com/getcommunityone/open-navigator/issues/1673), design page
[#1679](https://github.com/getcommunityone/open-navigator/issues/1679)). Nothing on this page is built yet. Each rule
lands with its own issue and pull request, and this page is updated when one does.

The owner reviewed the live site and reported five problems: the main map's colours don't tie to the charts below it,
a reader can't tell residents from officials among the speakers, a speaker's position and the jump to the video are
hard to find, the overall story is muddled, and the animated dots get in the way of the real navigation. A walk-through
the same day confirmed each one and traced it to code. This page records what was found, the rule that fixes each
problem, and why.

## What the walk-through found

Checked on December 3, 2026 at `https://www.communityone.com/` and `/stories/data-centers`, on a 1440 x 900 desktop
browser. Each issue holds the full evidence.

| Reported | Found | Issue |
|---|---|---|
| Map colours don't tie to the lower charts | Teal is "Spoke for" on the map and "Spoke against" in the chart under it; on Sites teal is "Operating" and red is "Cancelled". Stance colours and rank-ordered chart colours come from one list. | [#1674](https://github.com/getcommunityone/open-navigator/issues/1674) |
| Residents or officials? | The role is the third item in a small grey line, the position is a grey column heading, and no official is quoted on a screen whose headline is about officials. | [#1675](https://github.com/getcommunityone/open-navigator/issues/1675) |
| Hard to jump to the video | "Watch this moment" opens the recording at 0:00 in a new tab. Links that do carry a start time sit behind a collapsed list with no quote. | [#1676](https://github.com/getcommunityone/open-navigator/issues/1676) |
| The story is muddled | The home hero states four measures at once, the same total appears as three numbers, and the story's 15 screens put industry context between who spoke and what was decided. | [#1677](https://github.com/getcommunityone/open-navigator/issues/1677) |
| Animated dots conflict with navigation | The Over time screen autoplays 2,298 site dots with its own next, previous and slider beside the story's Next and progress bar. Hovering the home map autoplays a video. Most of a screen's content is in an inner column with a hidden scrollbar. | [#1678](https://github.com/getcommunityone/open-navigator/issues/1678) |

## The rules

### 1. A stance colour means only a stance

- Three colours carry a stance: teal for "Spoke for", red for "Spoke against", plum for "Spoke, no side". Their lighter
  tints carry the readings the map already draws (the public mostly opposed, what officials did). They come from
  `BOX_COLORS` in `web_app/src/components/home/storyColors.ts` and nowhere else.
- A chart of stances draws each stance in its map colour, whatever its rank. The largest share is not always teal.
- A chart of anything else (site status, concerns, years, kinds of meeting) takes its colours from `GROUP_COLORS` in
  `web_app/src/utils/houseTheme.ts`, which no longer holds the stance hues or their tints. A chart that needs more
  groups than that list has uses lighter and darker steps of one hue.
- One thing has one colour and one word on a screen. On Over time the strip and the map key use the same four status
  names and colours.
- The home map and the story's Overview map draw their key with one component, so the entries and words can't differ.
  The pink tint's entry says what it is: a reading of the meeting, where no speakers were counted.
- A unit test fails when a chart that isn't about stances is given a stance colour.

### 2. One speaker card

Every quoted speaker is drawn by one component (`QuoteCard`) on the story screens, the home map's hover card and the
video player. From top to bottom it shows:

1. the quote, verbatim;
2. a role chip and a position chip;
3. the name, place and date;
4. the watch button (rule 3).

- The role chip says Resident, Official (with the office when the record has it), Staff, Applicant or company, or
  Advocacy group. Residents and officials differ by label and by icon, not by colour alone. An unknown role reads
  "Role not on record". A role is never guessed.
- The position chip uses the stance colour and the stance's words.
- "Who spoke up" lists the public and officials as two labelled groups. Where the record has no officials' statements
  for the place, the group says so.
- A quote is listed under a position only when its words support it.
- A resident's name stays "First L." and nothing else about them is shown
  ([People in meetings](./people-claim-and-privacy.md)).

### 3. The watch control plays the quoted moment

- The control is a button with a play icon, in the same place on every card, at least 44px tall on touch.
- It plays the recording in the page at the quote's second, with the card beside it and a link out to the source.
- The label "Watch this moment" is used only when a start time is known. Otherwise it reads "Watch the meeting".
- A list of passages shows each passage's words with the matched term marked, so a reader knows what they will hear.

### 4. One measure, one arc

**The hero leads with the public's position by meeting.** The headline, the map's title, the map's fill and the first
tile all state that measure with the same number. Whether officials sided with the public is the next screen's point,
and the count of speakers is a detail on "Who spoke up".

- A state's fill comes from its meetings: the public against, the public for, both sides spoke, the public didn't speak.
- A total is served once and reused. Where two numbers must differ, each names its filter beside it.
- "Who spoke up" leads with one count. The other counting methods sit behind "How we counted".

**The story follows one arc**, and the progress bar names its chapters:

| Chapter | Screens |
|---|---|
| What's happening | Overview |
| Who said what | Who spoke up, Concerns |
| What officials did | What happened, Decisions |
| The record | Meetings, Agendas |
| What's next | Coming up, Gatherings, Nonprofits |
| For context | Sites, Over time, Proposals, Promises |
| Your answer | Your answer |

Screens keep their `?screen=` ids, and a screen whose data is empty is still dropped
([Topic stories, screen by screen](./topic-story-screens.md)).

**The home page under the hero has one primary action**, Find your town, with search beside it and one row of recent
decisions. The money game, How it works, Our Impact and Our Mission move to their own pages and stay linked from the
header and footer. A row with nothing analysed to show is not rendered.

### 5. Nothing moves unasked, and the story has one set of controls

- Nothing plays until the reader asks. The site timeline opens paused on its latest real year. A video starts on a click.
- A chart's own controls name what they step ("Year") and never say Next or Back. They sit with the chart.
- No content is reachable only through a hidden scrollbar. A screen's content scrolls with the page, or its column
  shows a scrollbar and a "more below" cue.
- Scrolling never passes a screen the reader hasn't seen.
- The progress bar shows names, and the Next button never covers content.
- A card's main button does the action itself.

## What stays

These were decided earlier and this work keeps them:

- One screen at a time, one green Next at the bottom right, one Close at the top right, and swipe on touch
  ([Topic stories, screen by screen](./topic-story-screens.md)).
- The stance colours themselves. The map is the most-seen chart, so the other charts move to it.
- No "AI reading" wording in visible labels; the method note under a chart names the classifier.
- Behaviour under `prefers-reduced-motion`, and keyboard access to the maps.

## Choices and reasons

- **Fix in place, not a rebuild.** Rebuilding the story as one long scrolling page would remove the pinned screens at
  the root, but it rewrites every screen's layout and the challenge page that shares it, and it undoes a layout the
  owner chose a week earlier. The five problems each have a smaller fix. If the scrolling rule in section 5 can't be
  met inside the pinned layout, that screen falls back to plain page scrolling.
- **The public's position leads, not officials against the public.** The headline already claims it, it has the largest
  base (341 meetings where the public spoke, against 179 where both took a side), and "officials sided against the
  public" needs it explained first.
- **The map fills by meeting, not by counted speaker.** Counted speakers are few (29 nationally on the day of the
  review), so six speakers can colour a state with 71 meetings.
- **Move the other charts, keep the stance colours.** Changing what teal means on the map would break every reader's
  memory of it and the tints built on it.
- **Play in the page.** A new tab at 0:00 loses the story and the quote. The video player the map already uses takes a
  start time.

## Order of work

One pull request per issue, in this order:

1. [#1674](https://github.com/getcommunityone/open-navigator/issues/1674) colours. Small, and it removes a wrong signal.
2. [#1676](https://github.com/getcommunityone/open-navigator/issues/1676) the watch control. The label is wrong today.
3. [#1675](https://github.com/getcommunityone/open-navigator/issues/1675) the speaker card, which carries the watch
   button from step 2.
4. [#1678](https://github.com/getcommunityone/open-navigator/issues/1678) motion, scrolling and controls.
5. [#1677](https://github.com/getcommunityone/open-navigator/issues/1677) the hero's measure, the story's chapters and
   the home page. Last, because it changes the most and reads best once the other four are in.

## Tests

- Unit tests for the colour rule, the watch label and link, and the role chip's mapping.
- `e2e/story-nav.check.mjs` keeps passing: landing on `?screen=`, paging, focus.
- A check that a story screen at rest has no running animation and no playing video.
- Each pull request re-walks the live page it changed and attaches before and after screenshots.

## Not yet verified

- Only the data center story and the home page were walked, on a desktop. Phone layouts and the other topic stories
  were not.
- Whether officials' statements are served for a story's place. If they aren't, rule 2 needs an API field.
- How many quotes have a start time on record. Rule 3 can't play a moment that isn't recorded.
- The map can only fill by meeting where the counts are served by state. Today the API serves the public-against and
  officials-against counts by state, and not the public-for or both-sides counts.
- "Animated dots" was read as the Over time timeline and the hover video. The owner hasn't confirmed that reading.
