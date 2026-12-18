---
sidebar_position: 66
title: Home page and data story usability refactor
description: What the owner's December 2026 usability review found on the home page and the data center story, the five rules that fix it, and the order of work (#1673).
---

# Home page and data story usability refactor

**Status:** approved by the owner on December 3, 2026 ([#1673](https://github.com/getcommunityone/open-navigator/issues/1673), design page [#1679](https://github.com/getcommunityone/open-navigator/issues/1679)). Each rule lands with its
own issue and pull request, and its section says so when it does. The same day the owner passed on five outside
reviews ([#1689](https://github.com/getcommunityone/open-navigator/issues/1689)); what they added is in [What the outside reviews added](#what-the-outside-reviews-added). Where
things stand, what is left and what waits on the owner are in [Where it stands](#where-it-stands).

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
| Animated dots conflict with navigation | The Over time screen autoplays 2,298 site dots with its own next, previous and slider beside the story's Next and progress bar. Most of a screen's content is in an inner column with a hidden scrollbar. | [#1678](https://github.com/getcommunityone/open-navigator/issues/1678) |

## What the outside reviews added

Five reviews written by others, passed on by the owner on December 3, 2026 ([#1689](https://github.com/getcommunityone/open-navigator/issues/1689)). They rate the data center story
between 4 and 8.2 out of 10. The second says it could not interact with the live map or test a phone, and the third
looked at a cold, headless session, so every point was checked on the live site at 1440 x 900 and 390 x 844 before
anything was filed. Several points were already true.

| Review | What it adds |
|---|---|
| 1. Map drill-down, 8.2 | The map should come earlier on a phone; a preview before drilling; what to do next; low-data states shouldn't dead-end |
| 2. Story and map, 7.4 | Counts on the map; missing coverage against no activity; chapters by the reader's question |
| 3. Reliability, 6.2 | Every screen loads at once and each shows its own failure; the story and the record page use different names |
| 4. Phone pass, 4 on a phone | The Over time map is hidden behind "More on this screen" while the timeline plays by itself; taps on sites |
| 5. Hands-on walk, 6.2 | Links without www fail; the same count shows different numbers; "hates" on thin evidence; the county card below the fold |

Each real finding, the reviews that raised it, its issue and its state on December 4, 2026:

| Finding | Reviews | Issue | State |
|---|---|---|---|
| On a phone the home map is under the fold and its boxes are about 3px | 1, 2, 5 | [#1690](https://github.com/getcommunityone/open-navigator/issues/1690) | Built |
| A state's counts aren't in the hover card; no counts on the map | 1, 2 | [#1691](https://github.com/getcommunityone/open-navigator/issues/1691), [#1737](https://github.com/getcommunityone/open-navigator/issues/1737) | The hover card is built. Counts printed on the map itself are open under #1737 |
| No next step when nothing is scheduled; low-data states dead-end | 1, 2 | [#1692](https://github.com/getcommunityone/open-navigator/issues/1692) | Open |
| Missing coverage looks like no activity | 2, 5 | [#1693](https://github.com/getcommunityone/open-navigator/issues/1693) | Open |
| Every screen loads at once; each part shows its own failure; the headline changes while loading | 3, 5 | [#1694](https://github.com/getcommunityone/open-navigator/issues/1694) | Open |
| Serve summary numbers from a snapshot | 3 | [#1695](https://github.com/getcommunityone/open-navigator/issues/1695) | Owner's call |
| The story and the record page use different names; the link between them loses the place | 3 | [#1696](https://github.com/getcommunityone/open-navigator/issues/1696) | Open |
| No Share control | 2 | [#1697](https://github.com/getcommunityone/open-navigator/issues/1697) | Open |
| On a phone the Over time map is hidden while the timeline plays by itself; small controls | 4 | [#1698](https://github.com/getcommunityone/open-navigator/issues/1698) | Built |
| A tap in a cluster opens the wrong site; the record lands out of view | 4 | [#1699](https://github.com/getcommunityone/open-navigator/issues/1699) | Built |
| A site's square leaves the site without saying so | 4 | [#1700](https://github.com/getcommunityone/open-navigator/issues/1700) | Built; owner decided 2026-12-11: the registry is named, never linked |
| The year label is clipped on Iowa | 4 | [#1701](https://github.com/getcommunityone/open-navigator/issues/1701) | Open |
| A link to a screen can open another screen on a phone; a stuck blank state | 5, and found while checking | [#1702](https://github.com/getcommunityone/open-navigator/issues/1702) | Built (the blank state was not reproduced) |
| Links without www return Not Found | 5 | [#1704](https://github.com/getcommunityone/open-navigator/issues/1704) | Owner's call |
| The same count shows different numbers | 5 | [#1705](https://github.com/getcommunityone/open-navigator/issues/1705) | Built |
| The county hover card is drawn below the fold | 5 | [#1706](https://github.com/getcommunityone/open-navigator/issues/1706) | Built |
| A county click does nothing; town rings can't be clicked | 5 | [#1707](https://github.com/getcommunityone/open-navigator/issues/1707) | Open |
| A state's view: no loading state, the key under the fold, national numbers in the state's list | 5 | [#1708](https://github.com/getcommunityone/open-navigator/issues/1708) | Built |
| Small copy and layout faults | 5 | [#1709](https://github.com/getcommunityone/open-navigator/issues/1709) | Open |
| "hates" on thin evidence | 5 | [#1711](https://github.com/getcommunityone/open-navigator/issues/1711), replaced by [#4419](https://github.com/getcommunityone/open-navigator/issues/4419) | Replaced: no strong verbs; see [Story captions](./story-captions.md) |
| 15 screens are too many; group them into chapters | 2, 3 | [#1677](https://github.com/getcommunityone/open-navigator/issues/1677) | Open |
| In Safari's engine the square charts collapse into solid blocks on a phone | Found while checking #1700 | [#1727](https://github.com/getcommunityone/open-navigator/issues/1727) | Built |
| The Over time map is about 120px tall on a phone, and a site is a 2 to 4px dot | Found while checking #1699 | [#1724](https://github.com/getcommunityone/open-navigator/issues/1724) | Built |
| A chart keeps re-fitting for some seconds after its screen opens on a phone | Found while checking #1700 | [#1731](https://github.com/getcommunityone/open-navigator/issues/1731) | Built |
| No keyboard path to a site's record on the national Over time map | Found in the review of #1699 | [#1726](https://github.com/getcommunityone/open-navigator/issues/1726) | Open |
| Competing Back and Next controls; a screen's name printed twice; the pinned left column clips | 3, 5 | [#1678](https://github.com/getcommunityone/open-navigator/issues/1678) | Open |

**Already there, nothing filed:** a way back to the country and a state switcher on a state's story; "Find your town";
construction against permanent jobs where claims are on record; shareable addresses; keyboard support.

**Proposals left to the owner, not filed:** the map as a fixed centrepiece beside every chapter with a metric switch; a
bottom sheet over the map on phones; neighbouring-state comparisons; moving "Apply for jobs" off the record page. Each
would replace a layout chosen recently. The second review's mock-ups use illustrative numbers; none is used.

## The rules

### 1. A stance colour means only a stance

**Built on December 3, 2026** ([#1674](https://github.com/getcommunityone/open-navigator/issues/1674)), with two
parts left open:

- Charts with one series (year dots, timeline boxes, bill-stage shades) still draw in the accent teal. Moving them
  changes the look of most story charts, so the owner chooses the rule first
  ([#1687](https://github.com/getcommunityone/open-navigator/issues/1687)).
- The story's Overview map can't show the pink entry, because it doesn't fetch the meeting readings. Its other entries
  match the home map's.

As built: the group colours are navy, amber, blue, ochre, light blue and slate. A chart group takes a stance's colour,
then a site status's, then the colour its own data gives it (a concern's), and only then a colour by rank
(`web_app/src/utils/groupColor.ts`). "Asked a question" is a lighter plum where a chart lists it apart from "Spoke, no
side". Charts of what officials did draw denied and blocked in the same red as "Spoke against", a moratorium in amber
and a mixed reading in plum.

- Three colours carry a stance: teal for "Spoke for", red for "Spoke against", plum for "Spoke, no side". Their lighter
  tints carry the readings the map already draws (the public mostly opposed, what officials did). They come from
  `BOX_COLORS` in `web_app/src/components/home/storyColors.ts` and nowhere else.
- A chart of stances draws each stance in its map colour, whatever its rank. The largest share is not always teal.
- A chart of anything else (site status, concerns, years, kinds of meeting) takes its colours from `GROUP_COLORS` in
  `web_app/src/utils/houseTheme.ts`, which no longer holds the stance hues or their tints. A chart that needs more
  groups than that list has uses lighter and darker steps of one hue.
- **A chart with one series is navy** (owner, 2026-12-08, rule (a) of
  [#1687](https://github.com/getcommunityone/open-navigator/issues/1687)). Its marks read `--series` (`SERIES_COLOR`,
  `GROUP_COLORS[0]`) from the house theme: the timeline's boxes and line, the heated-speaker boxes, the dumbbells' later
  dot and "Rose" line, the fit display's bars, the one-colour matrix grouping, and the bill stages (shades of navy). The
  asked city's pin and the hover cue on the map are navy too. Teal never appears on a chart that isn't about stances.
  `web_app/src/utils/singleSeriesColour.test.ts` fails if one of them goes back to teal.
- One thing has one colour and one word on a screen. On Over time the strip and the map key use the same four status
  names and colours.
- The home map and the story's Overview map draw their key with one component, so the entries and words can't differ.
  The pink tint's entry says what it is: a reading of the meeting, where no speakers were counted.
- A unit test fails when a chart that isn't about stances is given a stance colour.

### 2. One speaker card

**Built on December 4, 2026** ([#1675](https://github.com/getcommunityone/open-navigator/issues/1675)), except one line that waits on the owner (the last bullet but one).

Every quoted speaker is drawn by one component (`QuoteCard`) on the story screens, the home map's hover card and the
video player. From top to bottom it shows:

1. the quote, verbatim;
2. a role chip and a position chip;
3. the name, place and date;
4. the watch button (rule 3).

- The role chip says Resident, Official (with the office when the record has it), Staff, Applicant or developer, or
  Advocacy group. A served role that is none of these (Expert, Business owner, Other) shows the served words. Residents
  and officials differ by label and by icon, not by colour alone, and a role chip never uses a stance colour. An unknown
  role reads "Role not on record". A role is read only from the served role text and never guessed. The mapping is
  `speakerRole` in `web_app/src/utils/speakerRole.ts`.
- The position chip uses the stance colour and the stance's words: Spoke for, Spoke against, Asked a question, Took no side.
- "Who spoke up" lists the public's quotes and officials as two labelled groups. The API serves no official's own words
  for the story, only counts of meetings, so the officials group keeps those counts and says that officials' statements
  are not on record. A count of zero is left out, never printed.
- **Waits on the owner:** a quote is listed under a position only when its words support it. The record has the
  analysis's stance and the kept quote, and nothing that says the quote alone states the stance. Checking that needs a
  classifier pass (a paid run) or a rule the owner chooses. Until then every served quote shows under its served stance.
- A resident's name stays "First L." and nothing else about them is shown
  ([People in meetings](./people-claim-and-privacy.md)).

### 3. The watch control plays the quoted moment

**Built** ([#1676](https://github.com/getcommunityone/open-navigator/issues/1676)): the button, the in-page player, the label rule and the quoted
words in passage lists on December 3, 2026, and the start times on December 4 ([#1733](https://github.com/getcommunityone/open-navigator/pull/1733)). The analysis gave the
comments no time, so each quote is now placed in its meeting's timed captions: its words must occur exactly once in
that meeting, or it gets no time and its button keeps reading "Watch the meeting". On the local warehouse 27 of 29
quotes have a start time. The served site shows them after the warehouse is next published.

- The control is a button with a play icon, in the same place on every card, at least 44px tall on touch.
- It plays the recording in the page at the quote's second, with the card beside it and a link out to the source.
- The label "Watch this moment" is used only when a start time is known. Otherwise it reads "Watch the meeting".
- A list of passages shows each passage's words with the matched term marked, so a reader knows what they will hear.

### 4. One measure, one arc

**Two parts built on December 3, 2026; the rest is open ([#1677](https://github.com/getcommunityone/open-navigator/issues/1677)).**

- **"hates" and "loves" only for a strong lean** ([#1711](https://github.com/getcommunityone/open-navigator/issues/1711)). **Replaced on December 17, 2026 ([#4419](https://github.com/getcommunityone/open-navigator/issues/4419)): there are no strong verbs now. A lean title reads "In most meetings we've read in [place], residents who spoke …", and only when at least half of the scope's meetings on the topic are read and at least 60% of the meetings where residents spoke leaned one way. See [Story captions](./story-captions.md).** The owner's decision after the fifth review was to keep the
  strong verb, but only where the public spoke in at least 20 meetings at that scope and at least 70% of them leaned
  one way (75% since December 17, 2026, [#4364](https://github.com/getcommunityone/open-navigator/issues/4364)); a smaller majority reads "mostly opposes" or "mostly supports". The country still reads "America hates data
  centers" (283 of 341 meetings); Texas reads "Texas mostly opposes data centers" (17 of 18). The numbers and the
  reason are in [Story captions](./story-captions.md).
- **One number per count** ([#1705](https://github.com/getcommunityone/open-navigator/issues/1705)). The map's meeting total, "meetings read", the passage list's cap, ballots
  against decisions, the site counts on Sites and Over time, the public's lean on "What happened" and "51 states" each
  showed two numbers or two meanings. Each now has one, or says in words why two differ.

**The hero leads with the public's position by meeting.** The headline, the map's title, the map's fill and the first
tile all state that measure with the same number. Whether officials sided with the public is the next screen's point,
and the count of speakers is a detail on "Who spoke up".

- A state's fill comes from its meetings: the public against, the public for, both sides spoke, the public didn't speak.
- A total is served once and reused. Where two numbers must differ, each names its filter beside it.
- "Who spoke up" leads with one count. The other counting methods sit behind "How we counted".

**Names changed 5 Dec 2026 ([#1696](https://github.com/getcommunityone/open-navigator/issues/1696)):** Coming up is now Hearings coming up, Proposals Projects, Promises Jobs promised, Meetings Said in meetings, Agendas On the agenda and Gatherings Company meetings, the names `/data-centers` uses; see [Data stories](../guides/data-stories.md#one-name-per-record-1696).

**The story follows one arc.** The screens are reordered into chapters, and the progress bar names them. Today's order
is Overview, Coming up, Nonprofits, What happened, Who spoke up, Sites, Over time, Proposals, Promises, Concerns,
Meetings, Agendas, Decisions, Gatherings, Your answer. The new order:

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
([Topic stories, screen by screen](./topic-story-screens.md)). This order is for the data center story. The other
topic stories have a shorter screen list of their own, and #1677 decides whether they take the same chapters.

**The home page under the hero has one primary action**, Find your town, with search beside it and one row of recent
decisions. The money game, How it works, Our Impact and Our Mission move to their own pages and stay linked from the
header and footer. A row with nothing analysed to show is not rendered.

### 5. The timeline plays on request, and the story has one set of controls

- The site timeline keeps its year-by-year animation, but it starts when the reader presses Play. It opens on its
  latest real year. This changes one line of
  [#1348](https://github.com/getcommunityone/open-navigator/issues/1348), where the owner asked for the sites
  "ideally animated over time" and the screen was built to play once on arrival.
- A chart's own controls name what they step ("Year") and never say Next or Back. They sit with the chart.
- No content is reachable only through a hidden scrollbar. A screen's content scrolls with the page, or its column
  shows a scrollbar and a "more below" cue.
- Scrolling never passes a screen the reader hasn't seen.
- The progress bar shows names, and the Next button never covers content.

Status: the timeline part was built on December 3, 2026 under
[#1698](https://github.com/getcommunityone/open-navigator/issues/1698): it opens paused on its latest real year, the map
is shown first on a phone with its controls, nothing moves on landing, Play runs the whole history, the controls are 44 px
on touch, and the year controls are renamed "Earlier year" and "Later
year". The rest of rule 5 (hidden scrollbars, scrolling, names on the progress bar) stays with
[#1678](https://github.com/getcommunityone/open-navigator/issues/1678).

## What stays

These were decided earlier and this work keeps them:

- One screen at a time, one green Next at the bottom right, one Close at the top right, and swipe on touch
  ([Topic stories, screen by screen](./topic-story-screens.md)).
- The stance colours themselves. The map is the most-seen chart, so the other charts move to it.
- No "AI reading" wording in visible labels; the method note under a chart names the classifier.
- The home map's hover card and its muted video, as [Data stories](../guides/data-stories.md) describes them
  ([#1357](https://github.com/getcommunityone/open-navigator/issues/1357),
  [#1360](https://github.com/getcommunityone/open-navigator/issues/1360)). The review didn't name it, and
  `web_app/e2e/map-taps.check.mjs` keeps checking it.
- Keyboard access to the maps, and the reduced-motion behaviour: no autoplay, step-through only.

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
- **Keep the timeline's animation, drop its autoplay.** The owner asked for the animation on November 27, 2026, so
  it stays. What the review found awkward is that it moves on arrival and brings a second set of next and previous
  controls next to the story's own. A Play button the reader presses keeps the first and removes the second.

## Where it stands

As of December 4, 2026.

### Built

| What | Issue | Pull request |
|---|---|---|
| A stance colour means only a stance | [#1674](https://github.com/getcommunityone/open-navigator/issues/1674) | [#1688](https://github.com/getcommunityone/open-navigator/pull/1688) |
| The watch control plays in the page and only promises a moment it has; a quote's start time is found in the meeting's captions | [#1676](https://github.com/getcommunityone/open-navigator/issues/1676) | [#1686](https://github.com/getcommunityone/open-navigator/pull/1686), [#1733](https://github.com/getcommunityone/open-navigator/pull/1733) |
| The Over time timeline waits for Play; its map and controls show on a phone | [#1698](https://github.com/getcommunityone/open-navigator/issues/1698) | [#1703](https://github.com/getcommunityone/open-navigator/pull/1703) |
| "hates" and "loves" only for a strong lean | [#1711](https://github.com/getcommunityone/open-navigator/issues/1711) | [#1713](https://github.com/getcommunityone/open-navigator/pull/1713) |
| The county card is drawn in view and a click keeps it open | [#1706](https://github.com/getcommunityone/open-navigator/issues/1706) | [#1712](https://github.com/getcommunityone/open-navigator/pull/1712) |
| One number per count | [#1705](https://github.com/getcommunityone/open-navigator/issues/1705) | [#1716](https://github.com/getcommunityone/open-navigator/pull/1716), [#1718](https://github.com/getcommunityone/open-navigator/pull/1718) |
| A link to a story screen opens that screen and keeps its address on a phone | [#1702](https://github.com/getcommunityone/open-navigator/issues/1702) | [#1723](https://github.com/getcommunityone/open-navigator/pull/1723) |
| A tap on the Over time map opens the site aimed at, or a list when several overlap, with the record in view | [#1699](https://github.com/getcommunityone/open-navigator/issues/1699) | [#1725](https://github.com/getcommunityone/open-navigator/pull/1725) |
| The square charts draw one square per place in Safari's engine on a phone | [#1727](https://github.com/getcommunityone/open-navigator/issues/1727) | [#1728](https://github.com/getcommunityone/open-navigator/pull/1728) |
| A site's square opens its record in the page, and a link out says where it goes | [#1700](https://github.com/getcommunityone/open-navigator/issues/1700) (all but the owner's decision) | [#1729](https://github.com/getcommunityone/open-navigator/pull/1729) |
| One speaker card: a role chip and a position chip on every quote, and two groups on "Who spoke up" | [#1675](https://github.com/getcommunityone/open-navigator/issues/1675) (all but the owner's decision) | [#1735](https://github.com/getcommunityone/open-navigator/pull/1735) |
| A state's view says it is loading, keeps its key in view and sets national numbers apart | [#1708](https://github.com/getcommunityone/open-navigator/issues/1708) | [#1736](https://github.com/getcommunityone/open-navigator/pull/1736) |
| The map's hover card shows the state's counts beside the quote | [#1691](https://github.com/getcommunityone/open-navigator/issues/1691) | [#1739](https://github.com/getcommunityone/open-navigator/pull/1739) |
| On a phone a chart is painted once, in its final place; the screen a link names is in view from the first frame; no ResizeObserver notice in Safari's engine | [#1731](https://github.com/getcommunityone/open-navigator/issues/1731) | [#1740](https://github.com/getcommunityone/open-navigator/pull/1740), [#1758](https://github.com/getcommunityone/open-navigator/pull/1758) |
| On a phone the home map comes first, and a state too small to tap has a button | [#1690](https://github.com/getcommunityone/open-navigator/issues/1690) | [#1762](https://github.com/getcommunityone/open-navigator/pull/1762) |
| On a phone the Over time map is as tall as the room allows, and a site's mark is at least 6px wide | [#1724](https://github.com/getcommunityone/open-navigator/issues/1724) | [#1765](https://github.com/getcommunityone/open-navigator/pull/1765) |
| On a phone a story's page does not draw the header's row of topic chips: 53px more for every screen | [#1764](https://github.com/getcommunityone/open-navigator/issues/1764) | [#1766](https://github.com/getcommunityone/open-navigator/pull/1766) |
| On a phone every story screen fits above the bottom bar (20 did not) | [#1359](https://github.com/getcommunityone/open-navigator/issues/1359), [#1338](https://github.com/getcommunityone/open-navigator/issues/1338) | [#1767](https://github.com/getcommunityone/open-navigator/pull/1767) |

### Left, in order

1. **Phones** ([#1763](https://github.com/getcommunityone/open-navigator/issues/1763)): the home card's reading order on a phone. The home map first, the Over time map, the
   header's row of topic chips and the screens that ran under the bar are built (see "Built").
2. **Scrolling and loading** ([#1678](https://github.com/getcommunityone/open-navigator/issues/1678), [#1694](https://github.com/getcommunityone/open-navigator/issues/1694)): no hidden scrollbars, names on the progress bar, a screen's name
   printed once; fetch the screen in view and the next, with one notice for a failed load; on a wide screen, build each
   screen once while the story loads ([#1757](https://github.com/getcommunityone/open-navigator/issues/1757)).
3. **The story's arc and the home page** ([#1677](https://github.com/getcommunityone/open-navigator/issues/1677), [#1692](https://github.com/getcommunityone/open-navigator/issues/1692), [#1696](https://github.com/getcommunityone/open-navigator/issues/1696)): the hero's one measure, chapters, a "What
   you can do" screen for every place, one name per record type.
4. **Coverage and drill-down** ([#1693](https://github.com/getcommunityone/open-navigator/issues/1693), [#1707](https://github.com/getcommunityone/open-navigator/issues/1707)): tell places we don't record from places where it never came
   up; a county or a town opens its meetings. Both need the API.
5. **Officials in their own words** ([#1734](https://github.com/getcommunityone/open-navigator/issues/1734)): the story quotes the public and only counts officials. Needs the API.
6. **Small faults and follow-ups:** [#1709](https://github.com/getcommunityone/open-navigator/issues/1709), [#1697](https://github.com/getcommunityone/open-navigator/issues/1697), [#1701](https://github.com/getcommunityone/open-navigator/issues/1701), [#1710](https://github.com/getcommunityone/open-navigator/issues/1710), [#1714](https://github.com/getcommunityone/open-navigator/issues/1714), [#1715](https://github.com/getcommunityone/open-navigator/issues/1715), [#1719](https://github.com/getcommunityone/open-navigator/issues/1719), [#1722](https://github.com/getcommunityone/open-navigator/issues/1722), [#1726](https://github.com/getcommunityone/open-navigator/issues/1726), [#1737](https://github.com/getcommunityone/open-navigator/issues/1737), [#1738](https://github.com/getcommunityone/open-navigator/issues/1738), [#1756](https://github.com/getcommunityone/open-navigator/issues/1756), [#1759](https://github.com/getcommunityone/open-navigator/issues/1759), [#1760](https://github.com/getcommunityone/open-navigator/issues/1760), [#1761](https://github.com/getcommunityone/open-navigator/issues/1761).

The order puts faults that mislead or break a link before layout work, and leaves the story's arc late because it
changes the most and reads best once the rest is in.

### Waiting on the owner

| Decision | Issue |
|---|---|
| Links without "www" return Not Found for every page but the home page. The redirect is set where the domain is managed, not in this repository. | [#1704](https://github.com/getcommunityone/open-navigator/issues/1704) |
| May a site's source link point at a facility page that carries an attorney lead form, or should it cite the registry by name with no link? **Decided 2026-12-11 (owner): named, never linked.** `NO_LINK_HOSTS` in `web_app/src/utils/siteTimeline.ts` holds `suedatacenters.org`, and the Sites credit names the registry as plain text. | [#1700](https://github.com/getcommunityone/open-navigator/issues/1700) |
| 52 of the 283 "public against" meetings have no data center item on the agenda (the public spoke against in open comment). Should they count? | [#1717](https://github.com/getcommunityone/open-navigator/issues/1717) |
| Charts with one series still draw in the "Spoke for" teal. Move them to navy, or allow teal for a single series? | [#1687](https://github.com/getcommunityone/open-navigator/issues/1687) |
| Should a quote be listed under a position only when its own words state it? The record has the analysis's stance for the comment and the quote it kept, and nothing that says the quote alone states the stance. Checking needs a classifier pass over the quotes (a paid run) or a rule. Today every counted quote is shown under the analysis's stance. | [#1675](https://github.com/getcommunityone/open-navigator/issues/1675) |
| Serve the national story's first screen from a dated snapshot, and where it lives. | [#1695](https://github.com/getcommunityone/open-navigator/issues/1695) |
| On a phone, a preview on the first tap and the drill on the second? Today a tap opens the state at once, by an earlier choice. The rest of [#1690](https://github.com/getcommunityone/open-navigator/issues/1690) doesn't wait on this. | [#1690](https://github.com/getcommunityone/open-navigator/issues/1690) |

## Check in three engines

The phone work of December 4, 2026 produced one rule: **a change to what a pointer does, or to where something is
drawn, in a story is checked in a touch window in Chromium, Firefox and WebKit before it is called done.** Unit tests
here render static markup, and they passed while each of these was broken in a browser:

| What went wrong | Where | Found in |
|---|---|---|
| A tap did nothing unless it landed on a dot 2 to 4px wide | The Over time map | A touch window, any engine ([#1699](https://github.com/getcommunityone/open-navigator/issues/1699)) |
| A tap was placed a fifth of the map away | Firefox, under the phone layout's CSS zoom: it reports an svg's screen matrix in zoomed units | Firefox ([#1699](https://github.com/getcommunityone/open-navigator/issues/1699)) |
| Squares were drawn on top of each other | WebKit, under the same zoom: it shrinks a CSS pixel offset inside an svg twice | WebKit ([#1727](https://github.com/getcommunityone/open-navigator/issues/1727)) |
| A finger's tap was treated as a mouse click | WebKit reports the click's pointer as a mouse; the press before it says touch | WebKit ([#1700](https://github.com/getcommunityone/open-navigator/issues/1700)) |
| A tap between two squares opened one of them, not a list | Mobile Chromium and WebKit move such a tap onto the nearer target themselves; this one is right, and a check must accept it | Chromium, WebKit ([#1700](https://github.com/getcommunityone/open-navigator/issues/1700)) |

What follows from them, for code: place a pointer from an element's box on the page and its viewBox
(`pointerInViewBox`), never from the svg's matrix; place a shape by a percentage of its own box or by svg attributes,
never by a CSS pixel length; tell a tap from a click by its `pointerdown`.

The checks that do it are scripts run by hand against a running app, each taking `--browser chromium|firefox|webkit`:
`web_app/e2e/site-taps.check.mjs`, `site-squares.check.mjs`, `matrix-squares.check.mjs` and
`story-load-steady.check.mjs`. The last two record the page frame by frame while it loads
([#1731](https://github.com/getcommunityone/open-navigator/issues/1731)). `matrix-squares` reads the chart at the last
step before each frame is painted, so what it checks is what the reader saw; `story-load-steady` reads on each animation
frame and counts changes of the mark and of the screen's element as they happen. Timings are the reader's only against a production build
(`npx vite build`, then `npx vite preview`); a dev server is several times slower in WebKit. No job runs them automatically yet ([#1722](https://github.com/getcommunityone/open-navigator/issues/1722) asks whether one should). WebKit here is Playwright's build on Linux with
phone profiles, the nearest thing to an iPhone short of one.

## Docs with each change

[Data stories](../guides/data-stories.md) is the governed page for the story screens, the maps and the timeline. Each
item's pull request updates the part it changes: the colour key, the speaker card, the watch control, the timeline's
motion line, the screen order and the home page.

## Tests

- Unit tests for the colour rule, the watch label and link, and the role chip's mapping.
- `e2e/story-nav.check.mjs` and `e2e/map-taps.check.mjs` keep passing: landing on `?screen=`, paging, focus, the
  hover card.
- A check that the Over time screen shows no moving dots until Play is pressed.
- `e2e/home-cold.check.mjs` ([#1886](https://github.com/getcommunityone/open-navigator/issues/1886)): a fresh,
  national load of the home page fails on any "could not be loaded" card, and on a "No … activity" card whose lens has
  cards at `window=all` (the #1877 rule: widen, then say it failed only after one retry).
  `node e2e/home-cold.check.mjs --base http://localhost:5173`.
- For a pointer or layout change, the by-hand browser checks in three engines (see "Check in three engines").
- Each pull request re-walks the page it changed and attaches before and after screenshots.

## Not yet verified

- The data center story and the home page were walked on a desktop, and the home page, the Over time screen and one
  state's story at a phone size in a desktop browser. No real phone was used, and the other topic stories were not walked.
- The Safari faults were measured in Playwright's WebKit build with phone profiles, and the fixes pass there. Nobody
  has yet looked at the Sites screen or the Over time map on an iPhone.
- Officials' statements are not served for a story's place (checked on December 4, 2026): the API gives officials as counts of meetings. The officials group says so, and serving their words is [#1734](https://github.com/getcommunityone/open-navigator/issues/1734).
- Start times: on December 3, 2026 none of the 14 quotes the API serves for "Who spoke up" had one. After [#1733](https://github.com/getcommunityone/open-navigator/pull/1733), on the
  local warehouse, 27 of 29 quotes do. The served site shows them only after the warehouse is next published.
- The map can only fill by meeting where the counts are served by state. Today the API serves the public-against and
  officials-against counts by state, and not the public-for or both-sides counts.
- "Animated dots" was read as the Over time timeline. The phone review the owner passed on names the same timeline as
  its worst problem; the owner hasn't said so directly. If the home map's hover video was meant as well, that is a
  separate change to a behaviour the owner asked for.
