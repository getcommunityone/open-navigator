---
sidebar_position: 64
title: Story vote direction, speaker sources and phone fit
description: How story headlines read which way a recorded vote went, how the three speaker sources are reconciled, where the topic control sits in a title, and how each story screen fits a phone (#1290).
---

# Story vote direction, speaker sources and phone fit

**Issue:** [#1290](https://github.com/getcommunityone/open-navigator/issues/1290), following
[#1289](https://github.com/getcommunityone/open-navigator/issues/1289) (PR #1298), which added the stance minimum, the vote
check and the shared display rule. **Code:** `dbt_project/models/marts/data_center_decision.sql` (`vote_side`),
`api/routes/topic_caption_facts.py`, `web_app/src/utils/stanceEvidence.ts`, `web_app/src/utils/storyCaption.ts`,
`web_app/src/components/stance/useScreenFit.ts`.

## 1. Which way a vote went, not whether it passed

#1289 read a recorded vote as "for" when the motion passed and summed yes and no votes over a scope. A motion can restrict
data centers: nationally 11 of the 12 tallied decisions passed (79–10), but 5 of them were moratoriums or a denial
(Manitowoc County's 18-month moratorium passed 23–0). The summed votes turned "America hates data centers." into "America is
divided on data centers." on the strength of moratoriums.

**Decision.** `data_center_decision.vote_side` (dbt, a keyword reading of the item's own words, not a model's) says which way
each tallied vote went for the data center:

| Motion | Passed | Failed |
|---|---|---|
| Pause, ban or prohibit (`moratori`, `ban`, `prohibit`, `pause` in the headline) | `against` | `for` |
| Lifting, ending, repealing or rejecting a pause or ban (with a pause word in the headline) | `for` | `against` |
| An outcome of denied or rejected | `against` | `against` |
| A motion to deny (`deny`, `reject` in the headline only) | `against` | `for` |
| Anything else (approve, rezone, adopt rules, delay) | `for` | `against` |

Null without a tally recording both a yes and a no count, and on a tie. Alabama's one vote ("Data Center Zoning Ordinance
Delayed for Further Review", 8–1) is `for`, the owner's reading ("it can never read opposes").

The caption facts carry the counts as `votes.decisions_for` / `votes.decisions_against` (null when a serving copy lacks the
column). The votes **lean** a way when one side has two thirds of the tallied decisions (`VOTE_LEAN_SHARE`); mixed votes lean
neither way. Nationally (7 for, 5 against) the votes are mixed, so the title about the public stands: "America hates data
centers." A title against a clear lean still becomes "[Place] is divided on [topic].", its line opening "Recorded votes went
the other way: 3 of 3 decisions with a recorded vote went for data centers." An older server without the sides falls back to
#1289's summed votes.

## 2. Three speaker sources, reconciled

| Source | What it counts | Sets a stance? |
|---|---|---|
| Hand counts, `data_center_meeting_position` | Public comments on a data center item, by side | Yes: the minimum's "speakers" (#1289) |
| Caption comments, `data_center_comment` | Public comments our own caption segmenter found (self-introductions, the chair calling speakers), all years | **No**: their side isn't classified yet (epic #1232, phase 2) |
| Transcript reading, `data_center_meeting_lean` | One reading per meeting of the public's position | No (#1289): it is about meetings, not speakers |

Alabama showed all three disagreeing: "no public speakers in 24 meetings reviewed" (hand counts), "the public spoke in 8 (6
against …)" (the reading) and "62 public comments at 10 local governments" (captions). **Decision:**

- Where our captions hold comments, the page never says "no public speakers": the facts read "no speaker’s side is recorded
  in 24 meetings reviewed, and the 62 public comments in our captions are not sorted by side yet." The speaker figures on
  **Who spoke up** show a dash (not available yet), not 0, with "62 public comments are on record in our captions here, but
  no speaker’s side is recorded yet." 0 stays for meetings reviewed where nobody spoke and the captions hold no comment.
- Caption comments still don't count toward the minimum: a comment with no side can't make a place lean.
- The reading in the line under "Not enough recorded activity …" names its own source (#1313): "A reading of all 71 meeting
  transcripts found the public speaking on data centers in 8 (6 against and 2 split)."

API: `GET /api/topics/{topic}/caption-facts` adds `caption_comments: {comments, governments} | null` (data centers only).

## 3. The topic control is the noun in the title

The owner's phone screenshots: "Not enough recorded activity to say ( ▾ )." and "America mostly wants fluoridation ended (
water fluoridation ▾)." The topic control was appended in brackets whenever the title's words didn't contain the topic's
name.

**Decision.** Each topic's title wording (`againstTitle` / `forTitle` in `utils/topicPositions.ts`) marks the topic's place
with `{T}`, which becomes the control: "America mostly wants [water fluoridation] ended.", "Ohio mostly favors [gun
control].", "Arizona mostly opposes [Flock and license plate readers]." The insufficient title is "Not enough recorded
activity on [data centers] to say." A title whose words don't name the topic leads with it ("On [gun control]: …"), never in
brackets (#1313 made the same fix for the insufficient title). `utils/storyHeadlineTopic.test.ts` checks every topic's for, against and split titles: one control, no bracket, the
topic's words not repeated outside it.

## 4. Every screen fits a phone

The owner's screenshot (Alabama Meetings screen, Pixel): a 4-line headline, a line with the next screen's question tacked on
("… 159 passages in 2026. What is on the agenda?") and a chart cut off by the bottom bar.

**Decision.**

- A screen's supporting line no longer ends with the next screen's question (`dropNextQuestion` in `utils/dataStory.ts`);
  Next leads on. The closing screen keeps its own question.
- On a phone (under 768px) the headline is set at 19–24px and the inline Back, which the bottom bar repeats, is hidden.
- `useScreenFit` fits each screen above the bottom bar: the headline and its line stay; the panel keeps its blocks in order
  while they fit, the first one zoomed down (to 55% at most, a list to 75%) when it alone is too tall; later blocks and the
  screen's extras under the panel (the statement, the Overview's notes) wait behind **More on this screen**, which shows
  everything again. It measures in the screen's own coordinates, so a page still landing measures the same room. What
  gives way first inside a block is set out under "What waits before anything is zoomed", below.
- The series toggle is dropped under 431px; the count line opens.
- `e2e/story-fit.check.mjs` opens every screen at 360×740 and 412×915 and fails when the panel ends under the bar or the
  screen scrolls inside.

The phone header and the county map's phone layout are owned by #1304 and are not changed here.

### What waits before anything is zoomed (#1359)

`e2e/story-fit.check.mjs` reported 20 screens that ran under the bottom bar at 360 x 740 or 412 x 915 on December 4,
2026. Three earlier changes that day took it to 13 (the Over time map, the fit's loop guard, the header's row of topic
chips). The fit's last stage accounted for the rest, and each fault has its rule now. With them the check passes: every
screen of the data center story (the country, Alabama, Florida, Texas) and of the gun story for Alabama fits at both
sizes.

- **A zoom of up to a tenth is tried before anything waits.** For a few pixels too many, the whole block a little
  smaller is better than its note or its caption behind "More". If the block fits at 90% or more, it is zoomed and
  nothing is hidden. The rules below apply only when it does not.
- **A chart is never separated from its title and its key.** The fit takes a tall wrapper apart to find its blocks. It
  went into the chart's own frame, kept the title as "the first block" and hid the drawing: the gun story's timeline
  showed a title, a key, a note and a table button with no chart. A chart's frame is one block now, as a figure, a list
  and a table already were. So are a line of text and a control: a paragraph was being split into its links. The last
  stage, which takes a block apart when it is still too tall at the smallest zoom, leaves a chart's frame alone for the
  same reason.
- **The key, the source line and what the reader opened never wait.** The line under a chart that says where its
  numbers come from and what was left out can carry a caveat, so it stays with the chart. A block can also mark a part
  the reader asked for (`data-fit-keep`): the card of a milestone the reader picked on the trend chart. The card shown
  by default on arrival is not marked and can wait with the list it came from.
- **A figure too tall for the room leaves what stands after its drawing behind "More".** The note, the keyboard hint, the
  caption, the table buttons, a second chart: last part first, and only as many as it takes (`partsAfterDrawing` in
  `fitParts.ts`). Before, a figure stayed whole, was zoomed to its floor of 55% and still ran under the bar; the agendas
  chart is now drawn at full size with its key and note. The drawing and what stands before it never wait, which is
  what keeping a figure whole was for (#1349: a title must not stay over a map that waits). A figure that names a
  flexible part (`data-fit-flex`) gives way by that part instead.
- **A chart's frame does the same, and from the inside too.** Where a chart's frame is the first block (the topic
  stories), or is the drawing of a figure, what stands after the drawn element inside the frame may wait as well: a
  second drawing, or a list of the chart's points. The frame's key never waits. On the Meetings screens that is the
  trend chart's list of milestones, which was 600px of a figure that could not be made to fit.
- **The trend chart keeps its phone form under a zoom.** Under 560px it shows its milestones as a tap list, wider as a
  track. It went by the width it was drawn for, and inside a 0.55 zoom a 340px phone is 618 of the chart's own pixels:
  the zoom turned the tap list into the track at 55%, the figure got short, the fit took the zoom off, and the list came
  back. `useChartWidth` now also gives the host's width on screen (`screenWidth`), and the chart chooses its form by
  that.
- **The trend chart tells the fit its height, and a zoom found by the search is taken as it is.** The trend and its
  track are a frame behind their box, as the squares chart was (#1731): measured as they stood, the fit chose a zoom, saw
  the chart shrink, took the zoom off and saw it grow again, until the loop guard stopped it, sometimes on the unfitted
  state. Both now register their heights (`filledSvgHeight` in `chartFitHeight.ts`). A zoom the search finds is the
  same every time it is asked for, so the rule that a zoom only goes down for a second and a half is no longer applied
  to it: held to a smaller zoom chosen while the screen was still loading, the chart stayed too small afterwards. That
  rule still guards a block measured as it stands, and a block in which any chart has not registered its height: such a
  chart is measured a frame late, so the search's answer is not yet the same every time.
- **A block can mark detail that goes first.** `data-fit-extra` marks what a block can do without when room is short:
  the example meetings under each step of the outcomes chain. They wait before anything is zoomed.
- **A list is not zoomed under 75%, and its last rows wait.** At 55% a list's rows could not be read, and a long list
  still ran under the bar. Rows that end past the room wait behind "More", last row first; one row always stays, and if
  that row alone is too tall the same rule is applied inside it. The Alabama outcomes chain shows two of its six steps
  at 360 x 740, at a size that can be read, where it showed six at 55% with "More" under the bar.
- **A wrapper whose parts all wait is not left as an empty box.** Its own padding stayed on screen and pushed "More"
  down: the upcoming screen's list of bills (`wrapperShowsNothing` in `fitParts.ts`). Inside a figure the wrapper goes
  as its parts are shed, before the zoom is chosen, so the zoom is for what is left. A wrapper with words of its own,
  outside any of its parts, shows something and stays.
- **What is laid over a chart never waits.** A site's record opens inside the figure, after the chart, laid over it. It
  takes no room, so hiding it frees none, and it is what the reader just asked for. Only parts in the page's flow are
  shed. (`e2e/site-squares.check.mjs` caught the first build hiding the record on the shorter phone profile.)
- **"More on this screen" has 68px.** The control is 44px with a gap of up to 22px above it; 64px left it 2 to 3px
  inside the screen's padding on a block that used all its room.

What the fit still cannot do is make a drawing itself shorter than the room: a chart taller than the screen at the
smallest zoom stays and the screen scrolls. No screen is in that state today. Other charts that draw from their width
and have not registered their height (the dumbbell rows, the local actions, the county map) are still measured as they
stand.

### How the fit and the chart's width stay out of each other's way (#1731)

On a phone the chart used to re-lay itself out for two to three seconds after a screen opened, and its squares slid each
time. The causes were in three places, and each is handled where it happens. The result, measured on December 4, 2026
on Pixel 7 and iPhone 13 profiles in Chromium, Firefox and WebKit: the first frame that shows the chart shows it at its
final zoom and width, and nothing moves after it. The one exception is a headline that arrives after the chart
("What is left", below).

**In the chart**

- **The width is measured before the first paint.** `useChartWidth` reads its host in a layout effect, so the first drawing
  already has the real width. A reading of 0 (the fit hides a block with `display: none` for a moment) keeps the last real
  width; the 540 fallback is only for a render with no host at all, as in static markup. The decision is `chartWidthOf` in
  `chartSettle.ts`.
- **The squares slide only for a change of grouping.** A change of width (the zoom arriving, a window resize, the fit
  measuring again) places the squares at once. The chart turns the slide on with the `is-gliding` class for a render whose
  grouping changed at the same width (`shouldSlide` in `chartSettle.ts`) and holds it for the length of the slide. The
  entrance fade and reduced motion are unchanged.

**In the fit**

- **The fit measures the chart as it will be drawn, not as it stands.** The fit zooms the figure with CSS `zoom`, which
  makes the inside of the figure wider than its box (340 becomes 340 / 0.65 = 523). A chart that lays itself out from its
  box's width is a frame behind the box, so what stood in the page after a zoom was the old drawing in the new box, and a
  zoom chosen from it was wrong: 0.61, then 0.73, then 0.66 on a Pixel 7 profile. A chart now registers its `<svg>`, the
  element its width is read from and a function from that width to its height (`registerFitHeight` in
  `chartFitHeight.ts`; the squares chart gives `matrixHeightAt`). While the fit measures, it holds each registered
  `<svg>` at the height it will have, and lets go before the measure ends.
- **The zoom is found by trying it.** A figure with such a chart changes shape under the zoom (more squares to a row), so
  its height is not in proportion to the zoom. The fit lays the figure out at a few candidate zooms and keeps the largest
  that fits (`largestZoomThatFits` in `fitZoom.ts`, about eight layouts of the one figure). The same screen gets the same zoom every time it
  is measured, so a later measure changes nothing. Blocks with no such chart keep the old rule, the zoom in proportion.
  The loop guards (#1415) are unchanged.
- **The chart takes its new width in the frame the zoom is set.** After a measure the fit asks each registered chart to
  draw for the width it has now (`sync` from `useChartWidth`, called in a microtask because a measure can run inside
  React's effects). Left to its own observer the chart would notice a frame later, and that frame would show the old
  drawing in the new box.

- **The fit watches the headline as well as the panel.** The headline over the panel sets how much room the panel has.
  While the list of screens was rebuilt several times a load, the fit started over each time and caught a late headline
  by accident; now that the list is kept, it observes the headline's block and measures again when its height changes.

- **A block can name the part of it that gives way first ([#1724](https://github.com/getcommunityone/open-navigator/issues/1724)).**
  A zoom shrinks everything in a block, its words and controls with its picture. A block marks one part with
  `data-fit-flex` and the least height that part may have (the Over time map: 140). The fit shortens that part first
  (`flexCut` in `fitZoom.ts`) and zooms only for what is still over. If the block is too tall even at the smallest zoom,
  the part gives up what is left, down to 64px, so the block's controls end above the bar. Nothing waits behind "More"
  on that account: the part is drawn whole, only shorter.
- **The loop guard counts measures, and has two limits (`fitLoopGuard.ts`).** It allowed six observer calls in two
  seconds. Measured on December 4, 2026, the Over time screen measured seven times in 1.1 seconds as its parts arrived,
  and one change is often reported by both observers, so the fit switched itself off during an ordinary load and missed
  what came after: a block was let through before the map had its height, and "More on this screen" ended under the
  bar. The guard now stops the fit after more than twelve measures in two seconds (a layout that measures on every
  frame gets there in a quarter of a second), or after more than forty with no quiet two seconds between any two (a
  slow loop, paced by a timer, that never reaches the rate).

Only the squares chart registers today. Another chart that draws from its width joins by calling `registerFitHeight`
with its own layout function; until it does, it is measured as it stands, as before.

**In the story**

- **The screen in view is known by its id.** A story mounts every screen and drops the empty ones as each request
  answers, which moves every later screen up one place. The screen in view was kept as a position, so each drop left it
  pointing at a neighbour until a later pass corrected it: the bar named that screen, the fit worked on it, and the
  screen being read waited unfitted (two to three seconds in WebKit). `useStoryScreens` now starts on the screen the
  address names and keeps the same screen when the list changes (`keptScreenIndex` in `utils/dataStory.ts`), and the
  store each screen asks (`ActiveScreen.tsx`) holds the screen's id.
- **A phone keeps its list of screens.** The list was rebuilt whole each time a screen dropped out, up to five times in
  one load, because the pinned layout on a wide screen moves each screen into a wrapper of its own and React can't take
  one out. A phone's layout moves nothing, so there the list is kept and a dropped screen is removed (`actsKey` in
  `useActs.ts`): the screens that stay, and their charts, are built once.
- **A wide screen decides its screens once.**
  ([#1757](https://github.com/getcommunityone/open-navigator/issues/1757)) The pinned layout can't release one screen,
  so rather than change it, the set is decided in one step. `useSettledScreens` holds the full list (every screen not
  absent) until every request that decides the set has answered (`ready` in `dataCenterStoryPlan`, no `loading`
  availability in `TopicStory`), then drops the empty ones at once (#1002). After 2.5 seconds (`SETTLE_LIMIT_MS`) it
  commits what is known and allows one more step when the rest answers, so a slow request never holds the story and a
  screen that stays is built at most twice. The rule is the pure `settleScreens` in `utils/settleScreens.ts`. A phone
  takes the live list, as before. The other option, un-pinning one screen so React could remove it, would build a
  screen once, but it changes the layout every wide story depends on; the held list costs one extra build and touches
  no layout. `story-load-steady.check.mjs` now fails when the linked screen is built more than twice at 1440 x 900.

**One subscription decides both (changed 11 Dec 2026, [#1756](https://github.com/getcommunityone/open-navigator/issues/1756)).** The headline over the panel used to arrive after the chart sometimes and take another line, so the fit followed and the chart was drawn once more (0.2 seconds later in one Firefox run, 0.8 in one Chromium run): the headline read `useStoryData` and the chart its own `useChartData`, and the two could land in separate frames. Now `StoryScreenView` passes the page's own copy of the dataset and its load state to `ChartPanel` (`pageData`), and the panel draws that object instead of subscribing itself, so the headline and the chart change in the same commit. A panel with no page copy (a chart the page doesn't load) still reads the cache itself. Test: `ChartPanelPageData.test.tsx`.

**The ResizeObserver notice.** Safari's engine raised "ResizeObserver loop completed with undelivered notifications"
once on every desktop load of a story. Two observers on the title bar did their work inside the callback: one set
`--top-h`, which resizes every screen and the story's root (`useStoryScreens.ts`), and the other refreshed the pinned
layout, which changes the document's height (`useActs.ts`). A size changed while the browser was still handing size
changes out, and the element it could no longer tell was the root, or the document itself. Both now do that work on the
next animation frame, as the other observers on the page already did. The rule for a new observer: its callback asks
for work, it does not do work that changes a size.

**The checks.** `e2e/matrix-squares.check.mjs` reads the chart just before every painted frame on two phone profiles. It fails
when the chart is drawn at a width the page does not have, when it is painted at a second width that does not follow a
change of the headline above it (within three frames, one width for one change), when a square slides without a
regrouping, or when the squares are not at rest within two seconds of the first frame that shows them. `e2e/story-load-steady.check.mjs` opens a
link to one screen and fails when any other screen is marked as the one in view, when the mark is ever taken off the
linked screen, when a script error is raised (the notice above is one), or, on a phone, when that screen's element is
built more than once. It also fails when no screen dropped out while it watched, because then it has proved nothing:
use a place whose story loses screens (Oregon goes from 15 to 9). Both are run by hand, in three
engines; against a production build the numbers are the reader's (`npx vite build`, then `npx vite preview`).

### Changed 5 Dec 2026 (#1940): a short desktop window fits too

Owner screenshot: on `/stories/data-centers?state=TX`, Overview, in a window about 1000x600, the text column scrolled inside
itself and cut a line through the middle. Measured before the change, a column's `scrollHeight` against its `clientHeight`
on Overview: 1280x720 was 42px over, 1000x600 was 198px over. At 1000x600 eleven of the fourteen Texas screens were over
(from 34px on Over time to 198px on Overview, Jobs and Meetings).

- **The fold.** `useColumnFit` (`components/stance/useColumnFit.ts`) runs on a window 768px wide and up. When the text column
  is taller than the column, the lowest blocks fold behind "More on this screen" (`.stance-left-more`), last block first
  and only as many as it takes: "Across the U.S.", then the later findings, then the notes under the headline. The eyebrow
  card, the headline with its line, the nav row and the summary never fold. Folded blocks carry `fit-folded`, not the
  phone's `fit-hidden`, so the two fits never undo each other. "Less" brings them back, and the column then scrolls inside
  itself as before, because the reader asked for all of it.
- **The headline follows the window's height.** At 768px and up the story headline is `clamp(22px, min(2.8vw, 4.4vh), 42px)`,
  so a short window gets a smaller headline before anything folds.
- **The phone is unchanged.** `useScreenFit` still fits only below 768px, and the new fold only above it.
- **The check.** `e2e/story-fit.check.mjs` now has a desktop section (1280x720, 1366x768, 1440x800, 1536x864, 1000x600) that
  fails on a text column that scrolls inside itself or on a line of text cut by the column's top or bottom edge.
  `--only phone|desktop` runs one section; `--desktop-path` sets its stories.
