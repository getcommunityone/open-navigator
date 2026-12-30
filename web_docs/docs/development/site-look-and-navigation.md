---
sidebar_position: 38
title: Site look and navigation
description: Why every main tab scrolls to a section of the home page, and the one type system, teal and primary button the whole site uses (#975).
---

# Site look and navigation

[#975](https://github.com/getcommunityone/open-navigator/issues/975). The owner found the home page and the main tabs
inconsistent (25 Nov 2026). Measured in a browser, they were three different sites:

| Surface | Headings | Body | Primary button |
| --- | --- | --- | --- |
| Home | Playfair Display | Inter (its Source Sans 3 rule never matched) | teal `#0d9488` pill |
| Search | Inter | Inter | dark slate square (Tailwind `primary`) |
| Data Stories | Geist | Geist / Geist Mono | teal `#0f766e` square |

## Decision: every main link opens its own page

Since 16 December 2026 ([#4138](https://github.com/getcommunityone/open-navigator/issues/4138)) the header's links are
**Your Town** (`/your-town`), **Data Stories** (`/stories`) and **Search** (`/search`), and each opens a page. This replaces
the rule of "every main tab is a home section" (#1191): home had grown to one page of nine sections, and a reader who pressed
Search landed part-way down it. Why: [Top navigation decision](./top-navigation-decision.md). The header, the phone's bottom
bar and the place control: [Site navigation](../guides/site-navigation.md).

Home answers three things, in this order: what the site is for, your town, and the story map.

- **The place travels with the link.** On a scoped page (`?state=&city=`), a link carries that place. Home takes it ahead of
  the saved location, without overwriting it.
- **The lit link comes from the page's address only** (`utils/navActive.ts`): `/search` → Search; `/stories*` and
  `/challenge*` → Data Stories; `/your-town`, `/jurisdiction/*` and `/this-week/*` → Your Town. Nothing lights up while the
  reader scrolls home.
- **A topic button in the header row** (Data centers, Jobs and workforce, …) switches the home story in place and
  scrolls to its headline and map (#2687). The scroll is instant when the reader prefers reduced motion.
- **Arriving with a hash** (`/#data-stories`): the scroll settles again while the sections load their data, and
  stops as soon as the reader scrolls, clicks, presses a key or navigates. A hash for a section that moved opens its new page.
- **The home Data stories section follows the home page's place** (`?state=&city=`). Its label, its counts and its links
  all carry that place (CLAUDE.md, scope label rule).
- **Its counts are real.** They come from the same endpoints and `storyStats` as the hub, and the section says so while
  they load or when they can't.

## Decision: one type system, one teal, one primary button

- **Faces**, loaded once in `web_app/index.html`:
  - **Playfair Display** for display headings: every `h1`, every `h2` except small ones (`text-xs` / `text-sm` /
    `text-base`, where a high-contrast serif reads poorly), the story's sentence heading, screen headlines and card
    titles;
  - **Source Sans 3** for body text and controls;
  - **IBM Plex Mono** for small labels.

  They are set in `index.css` (`--font-display`, `--font-body`, `--font-label`), in Tailwind (`font-sans`,
  `font-display`, `font-mono`) and in the folio tokens the stories use (`--font-display`, `--font-sans`,
  `--font-mono`). Geist is no longer loaded.
- **Teal:** `#0f766e`, the logo's. It is Tailwind `primary-500` and `primary-600`, the home page's `TEAL`, and the
  stories' primary. `primary-500` sits under white text in the scope toggles, so it uses this darker teal (5.5:1, WCAG
  AA) rather than `#0d9488` (3.75:1). The `primary` palette was a dark slate; every app page that uses `primary-*` now
  takes the brand teal.
- **Primary action:** a bold teal pill. The home CTAs, the search button and the stories' **Start the story** and
  **Next** all use it. Folio squares every other corner on purpose; the primary action is the one exception (not the
  floating bar's answer choices, which share a row).
- **Width:** the hub lines up with the header's centred 1180px column. The story itself stays full-bleed because it is
  a scroller.

Change a face, the teal or the primary button here first, then in those three token places.

## Decision (27 Nov 2026, #1301): the place selector stays in the phone header

The owner asked for the location selector to stay in the header on phones, in the simple pin + ZIP form, with a quick
toggle to National. Below the menu breakpoint the header row now holds `HeaderPlacePhone`. With no town, it is a pin and
a ZIP field (`AddressLookup`'s ZIP mode, the same `resolveZipToChoices`). With a town, it is `[📍 town | National]`, one
tap each way. It folds in #1285's phone "× National" and uses the same `?scope=national` on Home. Narrow phones drop the
"Open Navigator" name, keeping the C1 mark, so the selector and the menu button fit at 390px. Details:
[Site navigation](../guides/site-navigation.md#phone-header-place-selector).

## Decision (8 Dec 2026, #2716): one meeting-count pair above every home topic map

Every home topic map, national and drilled, opens with the same two big numbers in one row (`MapMeetingKpis`). National: the
nation's meetings and the pointed-at state's ("2,493 meetings nationwide" and "128 in North Carolina"; with nothing pointed at,
"—" and "point at a state"). Drilled: the state's meetings and the pointed-at (else the page's own) county's. Each number is the
map's own count, "—" while it loads, never a guess. The title takes the full row and never wraps, so the map does not move on
hover (#2706). On a phone the pair shows and the map's top stays above 45% of the screen (#2518).

The drilled strip has no third number (#3079): the public-side and officials-side readings are retired (#3043, #3044), so it
shows only the state's and the county's meeting counts. A county label stays on one line and names the county alone
("in Halifax County"), so moving over the map never grows the row or moves the map (#2917).

## Decision (10 Dec 2026, #3107): the counts and the compact rows sit in the left panel, national and drilled alike

The owner asked for the drilled state to use "the same compact side bar as national" and for "the top KPIs" to move into
that left panel "to optimize space", consistent between the national map and a state. On a wide screen the left panel now
reads, in both views: the headline, Start, then the meeting-count pair (`MapMeetingKpis`, `variant="column"`), then
"What happens next" as compact rows three to a line (`HomeKpiRows layout="grid"`), then the hover quote card.

- The counts go into `map-kpi-slot` (`HomeStoryKpiSlot`), which each home topic card puts above its rows, and the map
  portals them there (`MapKpisInColumn`). The map keeps the same pair as its `ChartFrame` title for screen readers
  (#1409), so nothing is drawn above the map and the map moves up.
- The column pair is a three-column grid whose labels hold two lines, so pointing at a state or a county changes the
  numbers only and nothing under them moves (#2630). The national pair leaves its third column empty so it lines up with
  the rows.
- The drilled numbers card in the column has no box (`calloutPlacement` returns no class there) and the same rule above
  its rows as the national rows.
- On a phone nothing changes: the pair stays the map's hidden title, and the rows are the strip under the story.

## Decision (11 Dec 2026, #3179): the hover card higher, never cut off, and a sides row under the counts

Owner, 11 Dec 2026, on a short laptop screen (about 1229x543): "we still need the youtube meeting to show up higher on the
left and not cut off the bottom content and we need some kind of kpi for the counts that are green and red on the left based
on what is selected national or state". Every row of the numbers card stays (#2630); the hover card stays under it.

- **A tighter column on a screen up to 1000px tall** (`HomeV9.tsx`): a smaller headline (scaled by the screen's height), a
  compact Start, closed "How we counted" at the right of Start's row instead of on its own line, one-line count labels (the
  first label has two columns' room), and closer gaps. At 1280x600 the card now starts at 397px (was 556px), at 1280x800
  at 452px (was 556px), at 1440x900 at 462px (was 568px).
- **The lead sentence under the subhead moves behind "How we counted" on a wide screen** (`BasisLine foldLead`): on a state
  it said the state's meeting count, the number the counts at the top of the panel already show (#3176). Nothing is dropped;
  a phone keeps the line, since it has no counts in a panel.
- **The card never runs past the bottom of the screen.** The slot measures the room under it (`--map-card-room`,
  `HomeStoryDrill`, at least 140px); the video and its details keep their size and the passage scrolls inside the card.
- **No video, no box** (AGENTS.md "No colour without data"). A meeting with no recording shows its place, meeting and link
  with a small "No video" note; the empty "No video of this meeting" box of #3089 is gone, so the card is short.
- **The sides row** (`SidesKpiRow`, under the meeting counts): the meetings where the public spoke for it, against it and
  both ways on the question shown, with the map's swatches. Its rule and its numbers are in
  [Map colour rule, #3179](map-colour-rule.md#the-left-columns-sides-row-3179-2026-12-11).

## Decision (11 Dec 2026, #3316): "What happens next" lists only what is still ahead

Owner, 11 Dec 2026: "only upcoming things should appear in what happens next - unpast bills - past bills should show in
section above on left." Every row of the numbers card stays (#2630); only the grouping changes. `HomeKpiRows` (and the phone
strip) now draw two groups, "So far" first, directly under the meeting counts, then "What happens next".

- **What happens next** (still ahead): Coming up (meetings ahead); State bills pending (`pending_bills.total` from the
  topic's upcoming read); Ballot measures ahead (`counts.upcoming` of the ballot-measures read).
- **So far** (already happened): Votes; State bills passed and failed (`steps.bills.by_status.enacted` and `.failed` of the
  outcomes read, shown as "3 · 2"; pending and passed-one-chamber bills stay ahead); Past ballot measures with their result
  (`counts.passed` and `counts.failed`, "1 · 1"; a measure whose result isn't loaded is named in the row's sentence, not
  counted); News; Data center sites or Cameras.
- A count the API doesn't serve (no bill status, no ballot counts) shows "—", never a guess. Rows link where they linked
  before. Helpers: `pastBills`, `pastMeasures`, `upcomingMeasures` in `web_app/src/utils/homeOutcomes.ts`.
- On the national map the two ballot rows have no figure, because the measures are by state: they read "Ballot measures
  ahead: pick a state" and "Past ballot measures: pick a state", with no "—" (release review v1.0.0-rc.1, 2026-12-18).
  A state whose ballot measures aren't published yet reads "No ballot measures ahead tracked yet". Loading and a failed
  load keep their own states.

## Decision (10 Dec 2026, #3134): no Meetings row in "What happens next"

With the meeting count at the top of the left panel (#3107), the Meetings row under it said the same number again. The owner
dropped it: "what happens next was always supposed to be upcoming meetings". The rows are now Coming up, Votes, State bills,
Ballot measures, News, and Data center sites or Cameras where the topic has them (the rows AGENTS.md keeps, #2630). The
phone strip loses the row too; on a phone the count is in the story text above the map (the headline or the line under Start, #2740). On a county, every row is "—", and the county's
meetings are the second count at the top of the panel.

## Decision (8 Dec 2026, #2719): a drilled state is the home page's place

Drilling a home topic map into a state (the URL's `map_state`, #2304) makes that state the page's place while it lasts: the
header's place control names it ("AL", with National not selected), the header and hero searches carry `?state=AL`, and the
headline, scope line, numbers card and map all say Alabama. Drilling into a state other than the page's own drops the city; into
the page's own state keeps it. "← United States map" and the browser's Back end the drill, and the place the page had before
(the address's `?state=&city=`, else the saved place, else National) is back, because `map_state` is read as an override and
`?state=` is never rewritten. `map_state` stays the one place in the address (`homeDrilledPlace` in `utils/headerPlace.ts`).

### The county in the address (#4254)

Opening a county on a state's map, on the home cards or on a topic story, puts its 5-digit census code in the address:
`?map_state=AL&county=01125`. Loading that address opens the same county: it is outlined, named in the bar above the map
("Tuscaloosa County · Show all of Alabama") and its figures show. On the home page the link lands on the map, not on the top of
the page. The first county is a history push, so Back closes it; moving to another county replaces it, so Back never steps through
each one. Another state, or the country, drops the county. A code that isn't a county of the state shown is dropped from the
address and the state shows. The rules are in `utils/mapDrill.ts` (`mapCounty`, `withMapCounty`), `useMapCounty` and
`MapCountyOpen`. The Data Explorer already used the same `county` name.

The home page's Show me my money pop-up links to the town's own page, `/jurisdiction/:id/money`. Only the town is in that
address, never an address, home value or income the reader entered.
Story pages keep their own scope: their maps may show another state without changing the story's place.

## Decision (9 Dec 2026, #2975): the county quote card stays put, steps through quotes and turns the sound on

On a drilled home topic map, the county quote card sits in the left column under the numbers card, and its video plays
muted at the quoted moment. The card is meant to be used, not only glanced at:

- **It stays put.** The card shows the county the mouse rested on for a quarter of a second. When the mouse leaves the
  map, the card keeps that county. Passing over other counties on the way to the card doesn't change it. A new drill or the
  national map clears it. Under the map (no left column) the card follows the hover as before.
- **Previous and Next** (on the map since #3197, see below) step through up to five of the county's real passages (each place's top three, in the same best-first
  order as the single passage before: a side taken, then a vote or a named speaker, then the rest, newest first), with
  "2 of 5" between them. With one passage there are no step buttons.
- **Turn sound on** unmutes the playing video in place (YouTube IFrame API), without reloading it. The choice is kept for
  the visit, so the next quote or county starts with sound when it is on.

Phones show no hover card, so none of this changes there.

## Decision (11 Dec 2026, #3197): the quote controls sit on the map, beside the place

The owner asked for simple controls to go back and forward through a place's meetings, with the sound button next to
them on the map rather than in the left column, "so the user does not have to move their mouse so much".

- **Where.** On the home page, on the national map and on a drilled state, the hover card's Previous, "2 of 5", Next and
  sound buttons sit in one small pill just under the state or county the card is playing. When there is no room under
  it (Texas, Florida, a county on the bottom edge) the pill goes above it, and on the national map it goes above the
  "Click to drill down" badge, never on it. It is kept inside the map's frame. The card itself, with the video and the
  quote, stays in the left column under the numbers card; its own buttons are gone.
- **Which place.** The pill follows the place the mouse rested on for a quarter of a second, as the county card does
  (#2975), so crossing other places on the way to the pill doesn't move it. With the mouse on the pill, the card stays
  on that place and on the quote it was showing.
- **National map.** Previous and Next step through the state's quotes. A state still opens on the quote for the tile
  under the mouse (#1277); once the reader steps, the state keeps the quote they stepped to.
- **What shows.** Previous and Next only when the place has more than one quote; the sound button only when a recording
  is playing on its own (a mouse, without reduced motion or data). With neither, there is no pill. Phones show no hover
  card, so nothing changes there.
- **The rule.** `AGENTS.md` says nothing is laid over the map; this pill is the one dated owner exception. Nothing else
  goes on the map, and the pill never covers the video.
- **Code.** `web_app/src/components/home/MapQuoteControls.tsx` (the pill, its placement and the rested-place hook), used
  by `StoryStatesMap.tsx` and `HomeShapeMap.tsx`; tests in `MapQuoteControls.test.tsx`.

## Decision (11 Dec 2026, #3221): one hover card, beside the pointer, in plain words

The owner found the controls "awkward and unclear": too far from the pointer, on a different hover from the click to
drill down, and with no light explanation of what the buttons do. This replaces the "Where", "Which place" and "What
shows" placement in the #3197 decision above; the rest of that decision stands.

- **One card.** On the home page's national map the drill-down line ("Alabama · Click to drill down →") and the step
  and sound buttons are one hover card; the old badge drawn on the map is gone there (it stays on pages with no home
  slot). On a drilled state the same card has the buttons and no drill line. Clicking the drill line drills exactly as
  a click on the state does; the step and sound buttons never drill.
- **Where.** Beside the pointer's resting point on the place (right of and below it, `CARD_GAP` = 10 px), not beside the
  place's bounding box. Near the right edge it flips to the left of the pointer, near the bottom it flips above, and it
  stays inside the map's frame (`cardPosition`, pure, tested).
- **Which place.** As in #3197: the card follows the place the pointer rested on for a quarter of a second, and takes
  the pointer's position at that moment; with the mouse on the card it stays on that place and on that spot, so moving
  from the place to the card never switches places on the way (`useRestedPlace`).
- **Words.** The buttons read "◀ Previous", "2 of 5 quotes" (or "votes" under Official votes) and "Next ▶"; sound reads
  "🔇 Sound off" or "🔊 Sound on". Every button has a `title` and an `aria-label` that says what it does ("Show the next
  quote from Alabama", "Turn sound on").
- **The rule.** The card replaces the #3197 pill as the one thing laid over the map: a fewer-elements change. The dated
  exception in `AGENTS.md` still names "the pill"; its wording is for the owner to update (flagged on #3221).
- **Phones.** No hover card, so nothing changes.
- **Code.** `MapQuoteControls.tsx` (`cardPosition`, `pointInWrap`, `useRestedPlace`), `StoryStatesMap.tsx`,
  `HomeShapeMap.tsx`; tests in `MapQuoteControls.test.tsx`.

## Decision (12 Dec 2026, #3399): the hovered meeting is an overlay popup beside the pointer

The owner: "The mouse-over in state drill-down is not showing the left-hand meeting as an overlay popup. It is too far
down for people to see it. We also need to make sure they obviously drill down to the meeting summary, transcript and
video previews." The meeting card sat at the foot of the left column (below the fold on a 1366 by 768 laptop), and the
only way into the meeting was one small text link. This replaces the #3197 and #3221 placement of the quote card; the
numbers card rules (#2630) stand.

- **One popup.** Hovering a county on a drilled state, or a state on the national map, opens the meeting in the #3221 hover
  card itself: the video preview, the quote with its speaker and position chip, the place and date, Previous / Next with
  "1 of N quotes", the sound button and a close ✕ (#3269). The quote card is no longer in the left column. The numbers card
  keeps all its KPI rows, and a hover still changes only its reading. A state with meetings but no quote keeps the
  counts-only card in the column; a county's vote (Official votes layer) keeps its vote card there.
- **Three labelled buttons.** **Summary** (`/meetings/:id#summary`), **Transcript** (`#transcript`) and **Watch video**
  (`?t=<seconds>`, the quote's moment). With only a video id they go to `/meetings/video/:videoId`, which keeps the
  `#anchor` and `?t=` when it forwards to the meeting page. A quote with no recording or meeting page gets the three
  buttons disabled with the reason in plain words; no link is ever broken. `meetingPopupLinks` builds them.
- **The meeting page.** `MeetingDetail` has `id="summary"` (the summary section) and `id="transcript"` (the transcript, in
  `MeetingPlayer`), and scrolls to the hash once the page has loaded (`useScrollToHash`, which waits for the sections that
  load late).
- **Always on screen.** The popup's room is the map's box cut to what is on screen, less 8 px (`visibleRoom`). It sits right
  of and below the pointer, `POPUP_GAP` = 18 px away, flips left or above when it would not fit, and is clamped to the room.
  The pointer on the popup holds the place (`onHold`), so it can be reached; a click on the county still drills down.
- **Phones.** No hover, so a tap on a county opens the same card as a bottom sheet (`sheet`) with the same buttons. The
  national map still drills on a tap (a tap opens that state's counties); its sheet is not in this change.
- **Code.** `MapQuoteControls.tsx` (`meeting`, `sheet`, `MeetingButtons`, `visibleRoom`), `meetingPopupLinks.ts`,
  `StoryStatesMap.tsx`, `HomeShapeMap.tsx`, `MeetingDetail.tsx`, `MeetingByVideo.tsx`; tests in `meetingPopup.test.tsx`.

## Decision (13 Dec 2026, #3494): the popup shows a still of the recording, never a player

The owner saw YouTube's "Sign in to confirm you're not a bot" card fill the top half of the popup: an embedded player loads
YouTube's page, and logged-off readers often get the bot check in its place. Owner: "show the video to the left and ...
capture a thumbnail from each video and intelligently indicate if there is a play button".

- **A still, on the left.** The popup is 540 px wide, so the quote card's row layout puts the image on the left and the
  place, speaker and quote on the right; a narrow screen caps the width and the card stacks. The image is YouTube's own
  thumbnail (`i.ytimg.com/.../hqdefault.jpg`, loaded by the reader's browser; our server never fetches it). No player
  loads in the popup, so it has no sound button.
- **A play badge only when it plays.** The badge, and a click on the image, open Watch video's page at the quote's moment
  (`meetingPopupLinks(...).watch`, same tab). With no page to open there is no badge and nothing to click.
- **No image box when there is no picture.** No thumbnail, one that fails to load, or YouTube's grey "video unavailable"
  placeholder (`isYoutubePlaceholder`) leaves no image box.
- **Other recordings.** A frame captured once from a non-YouTube recording (Granicus, Swagit, Open Publica) goes in the
  same slot through `thumbnailUrl`; capturing and serving those frames is its own issue (#3500). The capture command is
  `python -m ingestion.meetings.thumbnails` (`capture --meeting-id ID --url URL`, or `batch --input recordings.jsonl`):
  one frame per recording, once, as `open-navigator`, one recording at a time with a pause between, stopping the run on a
  403, 429, login wall or bot check. YouTube links and web pages (players, not media files) are skipped. Frames go to
  `data/cache/meeting_thumbnails/<meeting_id>.jpg` and `bronze.bronze_meeting_thumbnail` (meeting_id primary key,
  source_url, frame_path, captured_at). The popup's still for a non-YouTube meeting is `thumbnail_url` from
  `meeting_openpublica` (Open Publica's own thumbnail, https only), carried by `GET /api/topics/{id}/states` on each
  `newest` row and passed to the card as `thumbnailUrl` by `StoryStatesMap.tsx`; a YouTube recording keeps its id-built
  still, and a meeting with neither shows no image box. Still open on #3500: serving the captured frames
  (`bronze.bronze_meeting_thumbnail`) as a dbt column on the served meeting rows (a dbt rebuild PR), choosing which
  recordings to feed the command, and the first run on a real host.
- **The close button stays (#3508).** The ✕ is pinned in the popup's top-right corner while the popup scrolls
  (`position: sticky`), white with a border so it reads on any background. The first row beside it (the "Click to
  drill down" bar or the reading) keeps 36 px clear on the right; a meeting card as the first row starts below it
  instead. Owner, 2026-12-13: "the close button in top right needs to always be there".
- **Code.** `QuoteCard.tsx` (`thumbnailUrl`, `playHref`), `StoryStatesMap.tsx`, `QuoteCard.css`; tests in
  `QuoteCard.test.tsx`.

## Decision (11 Dec 2026, #3275): the line over the map keeps its height

The plain-words line over a topic map (`ReadsSummary`) changes with the place under the pointer. When its height changed
too (one line for "Butler County: No meetings … yet.", two for "Morgan County: The public took no side on …"), the map
moved 19 px under a still mouse, onto a neighbouring county whose line had the other length, and back: the owner saw the
map "gyrate". The line now reserves two lines, and once a longer line has needed more it never gets shorter, so the map
can move once at most and never back. Anything new drawn above a map follows the same rule: its height doesn't depend on
the place under the pointer.

## Decision (12 Dec 2026, #3406): a map draws its outline first, then its shading

The owner saw a flat grey box where a drilled state's map goes, for a long time on a slow load. The box waited for the
readings (`useQuestionReads`, which asks the state's read first and then the national read) before drawing anything,
though the state and county shapes were in the browser a second or two before.

- **Shapes first.** `MapSkeleton` (`web_app/src/components/stance/MapSkeleton.tsx`) draws the static shapes as soon as they
  load: every state on the national map, or the drilled state's county lines (`stateCode`). They are the loading
  kit's grey with its one slow sweep (none under reduced motion); see [Loading states](loading-states.md) (#3687). The
  shading fills in when the readings arrive.
- **No numbers while loading.** The box holds no count, caption, legend or card. A placeholder never carries a figure.
- **One plain line.** After 2.5 s: "Loading Georgia's meetings…" (the national map: "Loading the meetings…"). A failure
  says "The map could not be loaded right now." with Try again, over the outline.
- **Faster server side.** `GET /api/topics/{topic}/question-readings` and `/outcomes` keep their answer for 60 s
  (`api/ttl_cache.py`; concurrent callers share one run; errors are never kept; fields unchanged).
- **Not done here.** On a drilled state the readings still wait for the national read, which only feeds the state's
  fallback colour; splitting that wait needs the drilled map to colour from the state's own read alone. (Done by #3408,
  below.)

## Decision (15 Dec 2026, #3408): a drilled state's map waits for its own read only

- **The state's own read colours it.** On the Comments layer, a drilled state's row of the map's states is built from the
  state's read alone (its `totals`, `drilledStateStance` in `web_app/src/components/home/questionReads.ts`), with the same
  colour rule as every other area. The national read, once it arrives, colours only the other states and lends the
  drilled state its hover words, never its colour (`withDrilledState`). So the drilled map picks counties, the state as
  one shape, or the towns from one read, with no flash from a national colour.
- **No wait on the national read.** `useQuestionReads` returns `shapeStance` and `shapeLoading` for the drilled map; the
  national squares keep `stance` and `loading`. Under Official votes, Officials vs. public or the people-who-spoke filter
  the state's row still follows the national paint, so those layers still wait for it. Which case applies is decided by
  what the reader asked for (the layer and `?spoke=`), never by whether the national paint has arrived, so no layer
  draws a Comments colour first and then switches.
- **`/outcomes` runs its queries side by side.** The fifteen or so step queries are independent, so they run concurrently
  with `asyncio.gather`, each on its own pooled connection, at most `OUTCOMES_CONCURRENCY` (4) at once per request, so
  one request never takes the shared pool of 20. The response is unchanged.
- **A drilled state asks for its own sites (second slice).** The drilled shape map's data center sites come from
  `site-points?state=XX` (`stateSitePointsQuery` in `web_app/src/components/stance/sitePointsQuery.ts`), not the whole
  country (about 1.2 MB raw). When the national entry is already cached, as on a drill from the squares map, the state's
  sites are cut from it and nothing is fetched (#2784 still holds). A state entry never fills the national one. No
  clustering in SQL yet: one state's sites are at most a few hundred points.
- **The national quote payloads wait for the national map.** On the data center story card, `meeting-mentions`
  (3 passages per state) and the per-state speaker quotes feed only the national map's hover cards (a drilled map quotes
  its counties, #2606), so they load only while the map shows the country. The card's `topics/{id}/states` read asks for
  no passages (`quotes_per_state=0`): the map reads only each state's counts, and that is the entry the hero prefetch
  already warms.
- **Measured on the local site (21 Dec 2026, #3408).** The local API answered `GET` with `Accept-Encoding: gzip`.
  Cold means the first request after the 60 s response cache had expired. Before figures are the 12 Dec 2026 local
  measurement on this issue, when a drilled state still downloaded the national payloads.

| Request | Before raw | After raw | After gzip | After cold TTFB | After warm TTFB |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /api/data-centers/site-points` | 1.24 MB | 1,446,119 | 203,567 | 0.110 s | 0.047 s |
| `GET /api/data-centers/site-points?state=AL` | (fetched the national body) | 17,762 | 3,264 | 0.015 s | 0.004 s |
| `GET /api/data-centers/site-points?state=GA` | (fetched the national body) | 51,554 | 7,890 | 0.005 s | 0.004 s |
| `GET /api/data-centers/meeting-mentions?quotes_per_state=3` | 315 KB | 343,790 | 56,559 | 0.424 s | 0.009 s |
| `GET /api/topics/100001/states?quotes_per_state=3` | 189 KB | 196,339 | 30,799 | 0.199 s | 0.005 s |
| `GET /api/topics/100001/states?quotes_per_state=0` | (card asked for passages) | 4,106 | 976 | 0.002 s | 0.003 s |
| `GET /api/topics/100001/question-readings` | about 229 KB | 283,305 | 37,129 | 0.010 s | 0.007 s |
| `GET /api/topics/100001/question-readings?state=AL` | (waited on national too) | 30,004 | 4,242 | 0.081 s | 0.007 s |
| `GET /api/topics/100001/question-readings?state=GA` | (waited on national too) | 35,304 | 4,843 | 0.004 s | 0.004 s |
| `GET /api/topics/100001/outcomes?state=AL` | 1.2–2.3 s cold | 3,435 | 1,377 | 0.003 s | 0.003 s |
| `GET /api/topics/100001/outcomes?state=GA` | 1.2–2.3 s cold | 4,500 | 1,900 | 0.005 s | 0.004 s |

  A drilled Alabama map now asks for 17,762 bytes of sites instead of 1,446,119, and 4,106 bytes of state counts
  instead of the 3-passage `states` body. Alabama holds 26 site points and Georgia 75, so SQL clustering is still
  unused. The national `meeting-mentions` and per-state speaker quotes load only while the map shows the country.

## Decision (13 Dec 2026, #3497): the left column takes the best of two layouts

Owner, 13 Dec 2026, with two layouts of the home page's left column side by side (a compact one, and one built of
cards): "combine the best features of these sidebars at national and state level". The same components draw the national
map's column and a drilled state's, so each change holds at both levels. Every row of the numbers card stays (#2630).

- **The question on top.** The sides row (`SidesKpiRow`) starts with the question it counts, in plain words (the reads'
  `question_label`, through `withQuestion` in `questionReads.ts`). "5 want it here" then says what "it" is. The Question
  menu over the map still picks the question; this line only names it beside the counts.
- **A bar of the two counts.** Under the two counts of residents (still the #3307 filter buttons), a thin bar shows them
  as shares, in the map's own colours. The swatches on the counts are its key. It's drawn only when at least one resident
  took a side and both counts are known, so there's no colour without data.
  The bar is part of the counts row, not a chart of its own: it repeats the two numbers printed above it, it's hidden
  from screen readers (the row's sentence says it), and the question line and the ⓘ say what it measures. So it doesn't
  get a `ChartFrame` of its own.
- **Kept behind the ⓘ.** The meetings for, against and both stay in "How this is counted" (owner, #3481). The card layout's
  second "Meetings" bar repeated the sides in another unit, so it isn't added.
- **So far beside What happens next.** In the left column (`HomeKpiRows` with `layout="grid"`), the two groups sit side
  by side, So far on the left, each under its own heading with the scope ("So far · National"), split by a thin rule.
  On the drilled map's card and on a phone they stack as before.
- **Not tracked, in words.** A row whose source isn't built for the topic reads "No votes tracked yet" (and so on) with no
  number (`kpiRowReading`). A row that's still loading, or a count the API doesn't serve, keeps "—".
- **Left out.** The card layout's "Divided" badge (the map's key already names Divided), a separate "See the calendar"
  link (the Coming up row already opens the calendar), and a passed/failed bar under State bills (the row already says
  "662 state bills passed, 3,197 failed").

## Decision (14 Dec 2026, #3519): the sides lead the topic map, and the popup stays off the numbers card

Owner, 14 Dec: "Maps and kpis and video flyout make it look good".

- **Pale blue for meetings with no clear side.** `NO_SIDE_RAMP` (#2952) ran to a dark navy, so nearly every state read
  mid-to-dark blue and the few states where residents took a side barely showed. It is now a pale ramp
  (`#EEF3FA` to `#9AB6DA`), still blue so it never reads as teal ("for") or red ("against"), with its darkest step lighter
  than the side colours. The key row is unchanged.
- **The popup stays in the map's column.** On a wide screen the hover popup's left bound is the map's left edge
  (`popupMinX`), so it never covers the numbers card; where the map column is narrower than the popup it falls back to
  the screen edge.
- **One solid button.** The drill bar and the Summary and Transcript buttons are outlined; Watch video is the one solid
  button, so the quote leads the card.
- **The reading sentence agrees.** "In the 40 meetings we read in 5 states, residents who spoke were divided …" (#4566; was "The 5 states we read were divided …"), and the sides' key labels read lower case and
  plural after a count ("7 meetings against the project, 2 want the project").

## Decision (14 Dec 2026, #3521): on a phone the Question picker has its own row

The Question and Compare pickers shared one row on every screen, so on a phone the question's select was squeezed to
36 px and showed no words. Below the `md` breakpoint the question now takes a full row and Compare sits under it, both
left-aligned; from `md` up the two share one row as before.

## Decision (14 Dec 2026, #3523): no blank band under the popup's drill bar

The meeting card under the drill bar kept a 14 px top margin from before the bar and the pinned close button (#3508),
which with the popup's gap and the card's padding left a blank band about 32 px tall. The margin is now 0; a card that
sits right under the close button still clears it (#3508's rule).
## Decision (14 Dec 2026, #3524): on a state with reads, the popup leads with residents' sides

The national map colours a read state by residents' sides, but its hover popup showed the topic's caption passages
(`quotes_per_state`), which only mention the topic. Under Public comments, with a question whose sides compare, each
read state's popup now steps through its residents' side quotes from the reads first (`areas[].quotes`, public speakers
only, against and for in turn, "First L." as served), each with its side badge and its recording's moment, then its
caption passages (`sidesFirstQuotes`). A state with no read side, All questions, the other Compare layers and the
people-who-spoke filter (#3307, which already shows one side) are unchanged.

## Decision (14 Dec 2026, #3530): a "spoke for / against" filter that matches no one is not applied

The people-who-spoke filter (#3307) lives in the URL (`?spoke=for|against`), so it travels with the topic chips and a drill.
On 14 December it came from Flock and license plate readers ("against the cameras") to Access to health care, where no
one spoke against the question, and the whole national map drew empty.

- **Where no area in the shown scope has a person on that side** (the national states, or the drilled state's counties),
  the filter is not applied: the map draws as it does without it.
- **The summary line says so** in plain words, "No one here spoke against it, so the map shows everyone", with a ✕ that
  clears the parameter. The parameter stays in the URL otherwise, so it applies again on a topic or place where it
  matches (the scope rule: a filter is never dropped silently).
- Where at least one person spoke on that side, the filter works as before.

## Decision (16 Dec 2026, #4238): the docs header matches the site's

- The name is **CommunityOne**, with **Navigator** on the second line. The site's header moves to the same name in
  [#4244](https://github.com/getcommunityone/open-navigator/issues/4244). "Open the site" links back.
- It runs the full width of the page, so the logo sits over the left menu and the search box over the right edge.
- Its left links are for readers: **Docs, Citizens, Policy, Data**. The Developers and Operations pages are for our own
  team. They are linked from the footer, at the same addresses, until they move to the private agile-navigator repository
  (its issue #41).

## Decision (18 Dec 2026, #4568): Close, Next and sideways strips never hide what they sit over

From the release review of v1.0.0-rc.1:

- **Close only on a sub-page.** The floating Close (lower right, `components/PageClose.tsx`) shows on a sub-page
  (`/decisions/12`, `/jurisdiction/<id>/meetings`, `/browse-topics/all`, `/where-towns-stand`, `/decision-stance`).
  The hubs are named in `HUBS` (`lib/pageClose.ts`): home, Settings, and the pages reached from the site menu or the
  footer (`/stories`, `/search`, `/browse-topics`, `/jurisdictions`, `/nonprofits`, `/your-town`, `/alerts`,
  `/policy-questions`, `/decisions-map`, `/how-it-works`, `/chat`, `/about`, `/corrections`, `/profile`, `/this-week`,
  `/explore`, `/developers`, `/data-explorer`). Those hubs have no Close. The header menu links only `/search`,
  `/chat` and the stories; `/browse-topics`, `/jurisdictions` and `/nonprofits` are footer links. A story keeps its
  own Close (`showsPageClose`).
- **Close never covers the footer.** On a page with Close, the footer ends with 72 px of room (a rule in `index.css`), so
  at the end of the page Close sits over blank space, never over the footer's words (the EIN line). Close is not hidden
  there: on a short page the footer is always on screen, and hiding it would leave no way out but Escape.
- **The story's fixed Next leaves room.** Every wide story screen keeps 88 px (plus the safe-area inset) under its content
  for the fixed Next, with or without reduced motion (#1678).
- **A sideways strip shows that more is there.** The home "What happens next" and "So far" cards, the story shortcuts, a
  town's tabs and the row of result kinds in search (`SearchKindTabs`, #5123, #5568) scroll sideways with no
  scrollbar. The edge where more is hidden fades
  (`hooks/useScrollEdges.ts` sets `data-more-left` / `data-more-right`; the rule is in `index.css`), and the fade goes
  when the reader reaches that end. Nothing is added, so the phone home layout keeps its height.

## Decision (30 Dec 2026, #5679): a playing recording moves out of the way when you scroll

On a meeting's or a decision's page, **Watch** opened the recording in the middle of the screen, and it stayed there while
the page scrolled behind it. The owner: "this scrolling is awkward and bad".

- It still opens large. Once the page scrolls more than 60 px it moves to the bottom-left corner (the bottom edge on a
  phone) and keeps playing from the same second.
- It is on the left because the Back button is at the bottom right.
- **Make the video bigger**, in its bar, makes it large again. Close works at both sizes.
- **One video.** A page that shows its own video (`MeetingPlayer`, #5678) plays there: Watch goes to it, and a claim's
  time plays in it when at least half of it is on screen. The popup opens only when there is no such video to use, such as
  a decision's page with "Watch & verify" closed.
- Code: `lib/recordingPopup.ts` (`scrolledAway`, `popupPlace`, `isOnScreen`) and `components/MeetingVideoContext.tsx`. Only class names
  change when it moves: moving the player in the page would restart the video.
