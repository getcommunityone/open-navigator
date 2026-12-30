---
title: Data stories
description: What the data stories hub and the Data Center Story are, who spoke for and against, how the story opens on an overview then asks its question after the record, how a story screen is built, how screens move on a phone, on a wide screen and with reduced motion, the cue on the next step, the voice rules for its sentences, how the place in scope is carried, and how to add a story.
---

# Data stories

:::note Changes
From 9 December 2026 each change has its own page under [Data stories changes](./data-stories-changes/index.md). The dated lines below are the history up to 8 December 2026.
:::

A data story opens on an **overview of the record**, shows what public meetings said one screen at a time, and only then asks its topic question so you can agree or disagree and see how other readers answered. Each screen of the record has a bold sentence computed from the data, one line of context, and a chart where every dot is a record you can open. Along the way, each contested screen asks the statement its record is about (Agree / Disagree / Not sure) and shows **where you sit** once you answer ([#981](https://github.com/getcommunityone/open-navigator/issues/981)); there is no separate challenge any more. The hub never leads with the question (#950).

The **Data Stories** item in the header scrolls to the Data stories section of the home page (`/#data-stories`), which shows the story's real counts and opens the story, the challenge and the index of every story at `/stories` ([#975](https://github.com/getcommunityone/open-navigator/issues/975)). The first story is the Data Center Story at `/stories/data-centers`.

The home page opens on the Data stories section ([#995](https://github.com/getcommunityone/open-navigator/issues/995)) and runs in the header's order: Data stories, Your town, How it works. Then come Impact, the line "Every local decision, in one place." and, last, search ([#4137](https://github.com/getcommunityone/open-navigator/issues/4137), owner, December 16, 2026). The section's map draws each state as small boxes ([#1087](https://github.com/getcommunityone/open-navigator/issues/1087), described below), and hovering one shows a card quoting that state: a speaker's own words with their recorded side ("Spoke against · Business owner") where one is on record, otherwise a meeting passage chosen as described under "Which meeting a map card quotes" ([#1230](https://github.com/getcommunityone/open-navigator/issues/1230)), verbatim, with the place, date, meeting and a link to the moment in the recording. Under it, **Browse topics** opens the story's screens (who spoke, projects, decisions, environment and resources, jobs) for the page's place. On the home page, the Data stories section leads with the story's conclusion, **America hates data centers.**, with its subtitle and a line giving the real speaker counts behind it. The headline shows only while the national record backs it (see [Story statements and where you sit](../development/story-statements-where-you-sit.md#decision-conclusion-headlines-shown-only-when-the-record-backs-them-989)); otherwise the story's question shows. **Start the story** comes right under it, in view on a laptop and a phone. The hub card does the same ([#989](https://github.com/getcommunityone/open-navigator/issues/989)). The section names the story (**The Data Center Story**). It has a US map with one marker per state where a data center came up in at least one meeting; a marker's size follows that real count and clicking it opens the story for that state. The page's own place is highlighted, with its counts and a **Start the story** button named for that place. Under the box, **All data stories** lists every story there is, and says so plainly while there is only one ([#985](https://github.com/getcommunityone/open-navigator/issues/985)).

Under **Search your community**, a **Find your town** button opens the location picker ([#1179](https://github.com/getcommunityone/open-navigator/issues/1179)); once a place is set it reads "[Town, ST] · Find another town". No list of "launch cities" is hard-coded anywhere in the web app: any place the geocoder finds can be picked, and a page with no meetings for it says so (for example "No meetings on record for X") rather than the picker refusing the place. Search no longer offers "Include all of [county]", which only worked for four hard-coded cities; bringing it back from data for every city is tracked separately.

*(Home card: removed 26 Nov 2026, [#1182](https://github.com/getcommunityone/open-navigator/issues/1182); the points remain on the Data Center Story's opening screen.)* Under the headline and its subtitle, the hero's left column lists up to three numbered points, each with a round teal icon, a bold title and a line with the real figure ([#1122](https://github.com/getcommunityone/open-navigator/issues/1122)). The titles are fixed; every figure is national and comes from `GET /api/data-centers/positions`:

1. **"Communities are saying no."** The meetings (and states) where Jev read the public as mostly opposed (`lean_totals.public_against_meetings` / `public_against_states`), then (only when the meeting reading is missing) "29 speakers counted by hand in 4 states: 18 against and 3 for." from the counted speakers in `totals`, with the number of states counted from `by_state` (states with any counted speaker), never hard-coded ([#1134](https://github.com/getcommunityone/open-navigator/issues/1134)).
2. **"Projects are being stopped."** The meetings whose data center outcome Jev read as tabled or deferred, denied or a moratorium (`lean_totals.stopped_meetings`).
3. **"Where officials and speakers differed."** The meetings (and states) where officials were mostly for data centers and most public speakers against (`lean_totals.disagreement_meetings` / `disagreement_states`, the #1113 rule; plain words since #4566).

**The card states that count once ([#1760](https://github.com/getcommunityone/open-navigator/issues/1760)).** The map's title and the paragraph of counts both say in how many meetings officials were for it and most public speakers against (#4566 wording). Both read one figure, for the nation and for a state: `disagreement_meetings` in the caption facts for the scope in effect (`GET /api/topics/data-centers/caption-facts`, which for the nation equals `lean_totals.disagreement_meetings`). The title used to add up the states' rows of `GET /api/data-centers/positions` instead, and on December 4, 2026 that sum was 22 where the nation's own figure was 23, so the card printed both. Why the states' rows are one short is not traced yet ([#1772](https://github.com/getcommunityone/open-navigator/issues/1772)). While the facts load the title states no such count, so the rows' figure never shows for a moment and then changes. A page with no caption facts for its map (the candidate topic card) still uses the map's own rows. The topic story's page (`/stories/<topic>`) passes its facts the same way. The nation's title reads "In 23 meetings on data centers, U.S. officials were for it and most public speakers against"; a state's reads "In ... meetings on data centers, Georgia officials were for it ...". The rule is `officialsMeetingsFor` in `web_app/src/components/home/officialsCount.ts`, with tests.

Jev's figures are labelled "AI reading", because they are a classifier's reading of the transcript, not counted speakers. A point with no data (a 0, or `lean_totals` null because `data_center_meeting_lean` isn't loaded) is left out and the rest are renumbered; a sentence with no data is dropped from point 1. On a page scoped to a place, each point uses the place's own figure where it has one and otherwise the national figure, starting **"Nationally:"** ([#1134](https://github.com/getcommunityone/open-navigator/issues/1134), see below). Under the points, a large pill **Start the story for [place] →** keeps the page's scope, and a second pill **Next story: Short-term rentals →** (from `nextStoryLink` in `storyNav.ts`) carries it too. On a phone the points stack above the map and both buttons are full width. The copy is built by the pure helper `web_app/src/utils/heroPoints.ts`, with tests; the map on the right is unchanged.

The home map is now drawn like the Explore map: each state is a grid of small square boxes in its own shape (Alaska and Hawaii where the Albers map puts them), not a pin ([#1087](https://github.com/getcommunityone/open-navigator/issues/1087)). Where speakers are on record, a state's boxes are split in bands by the real counts of those who **spoke against**, **spoke for**, **asked a question** or took **no side** (from `data_center_meeting_position`, served nationally as `by_state` on `GET /api/data-centers/positions`); a caption gives the number of speakers and states behind the split. A state with meetings but no speaker on record is one grey (**Came up at meetings, no side known**) and a state with no meetings stays the empty tint, so no split is ever drawn without real counts. Hovering a box (tapping, on a phone) shows one of that state's real passages, cycling through them across its boxes, with the place, date, quote and the state's speaker counts; clicking opens that state's story. A data table under the map lists every state with its meetings and speaker counts and links to its story, for keyboard and screen readers. The hover card ends with a full-width **Open the [State] story →** button (at least 44px tall, on desktop and phones), not a line of small text ([#1187](https://github.com/getcommunityone/open-navigator/issues/1187)). Under the map the legend is compact (8px swatches, 11px text), and the note on how the split is counted sits with the data table under **How to read this map · data table**, so the first desktop screen keeps room for Browse topics. The legend's note under **How to read this map** is the one place that names the classifier (#1236). The short-term rentals card uses the same map without a split, shaded by meetings only. Each state's outline is drawn over its boxes, and a state with meetings but no recorded stance is grey, light to dark by its real meeting count ([#1103](https://github.com/getcommunityone/open-navigator/issues/1103)). The legend has four entries: Spoke against (red), Spoke for (teal), Spoke, no side (plum) and Came up at meetings, no side known (grey, darker = more meetings), then **No meetings found** for the empty tint (the words are from [#1769](https://github.com/getcommunityone/open-navigator/issues/1769)). When a state has no counted speakers but the public mostly opposed in a meeting, a fifth entry, **The public was mostly against at a meeting** (a lighter red), says how that tint differs from red Spoke against: it is about a meeting as a whole, not counted speakers. The home map, the story Overview map and the county map build their key from one helper (`stanceMapKey` in `StoryStatesMap.tsx`), so the same data gets the same entries and words; the Overview map draws no pink entry because it doesn't fetch the meeting readings. A speaker who only asked a question is drawn as No side, while hover cards still say "asked a question" ([#1110](https://github.com/getcommunityone/open-navigator/issues/1110)). Hovering shows a quote card ([#1108](https://github.com/getcommunityone/open-navigator/issues/1108)). It carries the meeting's own recording thumbnail with "Hear it at m:ss", the place and date, the quote verbatim and large, and the speaker card described under Public comments (role chip and position chip, then the shortened name, place and date; no photo and no avatar). The meeting video popup uses the same card without the image.

Beyond counted speakers, both maps show an **AI reading** of each data center meeting ([#1117](https://github.com/getcommunityone/open-navigator/issues/1117)). Jev, a classifier, read every meeting's transcript and judged whether the members of the public who spoke, and the elected officials, were mostly against, mostly for or split (`data_center_meeting_lean`, served as `public_against_meetings` and `disagreement_meetings` on positions `by_state` and meeting-mentions `by_place`). A state or county with no counted speakers but at least one meeting where the public mostly opposed a data center (probability at least 0.7) is a lighter red, labelled **The public was mostly against at a meeting**; counted speakers keep their own colours. Where Jev read the public as opposed and officials as supportive, and the meeting wasn't a moratorium, a denial or an approval of rules (**officials for, most public speakers against**), the map draws nothing extra (the owner preferred no dark outlines); it is stated in the hover card, the readout and the data table. The hover card and readout add a line such as "The public mostly opposed in 2 meetings; officials were for and most public speakers against in 2 meetings." (#4566) only when a count is above 0, and the data tables add both columns. "Supported" and "mixed" readings are never shown, because hand checks found them unreliable. The state drill-down also draws each county's border as a thin line over its dots, and it tells towns from counties the way printed maps do: towns and cities stay dark and bold beside their ring, while county governments are small, uppercase, letter-spaced grey text at the county's centre ("FAYETTE COUNTY"), placed after the towns. Method and limits: [Data center meeting lean](../development/data-center-meeting-lean.md). On a phone, one tap on a state opens its story ([#1120](https://github.com/getcommunityone/open-navigator/issues/1120)); there is no hover there, so the quote card is a desktop affordance. **Changed 26 Nov 2026 ([#1222](https://github.com/getcommunityone/open-navigator/issues/1222)):** on a phone, the first tap on a state that has a quote card now shows **that state's** card, and its **Open the [State] story →** button opens the story. The page's scope label, map highlight, state select and charts then change to that state. A tap on a state with no card, or a second tap on the state already shown, still opens its story directly. When the card's state is the page the reader is already on, the card says **You're reading the [State] story** instead of offering a button that would do nothing. Before this change a tap focused the map, the keyboard's starting state (the page's own) took the card, and the button always led back to the current page. Keyboard focus still starts on the page's state.

**Changed 15 Dec 2026 ([#3102](https://github.com/getcommunityone/open-navigator/issues/3102)):** the Short-term rentals story map has a **Where it's allowed** tab (`?layer=rules`; Comments stays the default) in a state where a place's own law has been read, today Alabama (Tuscaloosa). It shades the areas inside the city where the zoning ordinance sets different rules, from `GET /api/short-term-rentals/rule-areas`. A click on an area opens its rule and the section it comes from. See [Codified law storage](../development/codified-law-storage.md). Since 16 Dec 2026 (#4050) it also shows each area's license cap, and the number of rentals the city says are active, with the date and the meeting it was given in.

**Changed 9 Dec 2026 ([#2960](https://github.com/getcommunityone/open-navigator/issues/2960)):** the Access to health care story map has a **Health center locations** tab (`?layer=health`; Comments stays the default), drawn like the camera layer: server-clustered HRSA health center sites from `GET /api/health/center-clusters`, on the national map and a drilled state, with the HRSA credit. A pin opens the site's name, address, phone and website. The map also draws from the per-state counts alone (`quotes_per_state=0`) instead of waiting for the hover quotes, and the headline and the map count meetings from the same source. See [Homeless resources](../data-sources/homeless-resources.md).

**Changed 8 Dec 2026 ([#2709](https://github.com/getcommunityone/open-navigator/issues/2709)):** the Jobs and workforce story map has a **Job centers** layer (`?layer=jobs`), shown on that topic only and drawn like the shelter layer: one counted circle per state nationally, numbered clusters on a state map, then single American Job Centers. A center's card shows its name, type, address, phone and website. Points come from `GET /api/job-resources/points?state=`; centers that could not be placed are not drawn. The layer credits the U.S. Department of Labor, CareerOneStop, and a center placed by OpenStreetMap's geocoder also carries "Geocoding © OpenStreetMap contributors" with a link. See [American Job Centers](../data-sources/job-resources.md).

**Changed 16 Dec 2026 ([#4044](https://github.com/getcommunityone/open-navigator/issues/4044)):** the key under the Job centers and Shelters layers has one entry for grouped pins, and it names that layer's places ("Number: job centers close together", "Number: shelters close together"). Before, it also listed "Number: data center sites close together" on maps that draw no data centers. The Data centers layer's key is unchanged. Logic: `layerClusterKey` and `siteLayerKey` in `web_app/src/components/stance/siteMarkers.ts`, tested in `locationClusterKey4044.test.ts`.

**Changed 8 Dec 2026 ([#2675](https://github.com/getcommunityone/open-navigator/issues/2675)):** the homelessness story map has a **Shelter locations** layer, picked with the layer switch (`?layer=shelters`) and shown on that topic only; on any other topic the parameter is ignored, as in [#2405](https://github.com/getcommunityone/open-navigator/issues/2405). It works as the data center layer does: one counted bubble per state on the national map, then numbered clusters on a state map that zoom in on a click, down to single shelters. A shelter's card shows its name, city and address, phone, website, its source with the credit the source asks for, and a directions link. Points come from `GET /api/homeless-resources/shelter-points?state=` (`public.homeless_resource` rows that are shelters with coordinates). Domestic violence shelters (`location_withheld`) are never in the response, on the map or in a count, and the layer note says they are left out to keep their locations private. With no shelters mapped, or if the request fails, the map says so ("No shelter locations are mapped in Idaho yet, so the map shows comments.") and shows no stand-in points. The home page cards do not have the layer yet. Logic: `ownLayer` and `resolveLayer` in `web_app/src/components/stance/mapLayer.ts`, tested; the API test is `tests/test_api_shelter_points.py`.

**Changed 15 Dec 2026 ([#3979](https://github.com/getcommunityone/open-navigator/issues/3979)):** a place card in the left column (a shelter, a job center, or a data center site) stays only while that topic is on screen. The home map does not remount when the reader switches topics, so a shelter card opened on Homelessness and shelters used to remain under So far and What happens next on Entertainment. The card is drawn only when every place belongs to the topic (`topicPlaceCard` in `mapLayer.ts`). A fresh load that has not opened a place shows no card. Entertainment has no locations layer, so it never shows a shelter card.

**Changed 8 Dec 2026 ([#1687](https://github.com/getcommunityone/open-navigator/issues/1687)):** charts with a single series draw in navy, not teal. Teal is "Spoke for" on the map, so the one-colour charts below it (the timeline's boxes, heated speakers, the dumbbells' later year, the fit bars and the bill stages) now use the navy `--series` colour. The asked city's pin and the map's hover cue are navy too. Stance charts keep the stance colours.

**Changed 8 Dec 2026 ([#1252](https://github.com/getcommunityone/open-navigator/issues/1252)):** a finger tap counts as a touch on every device. A touch-screen laptop or an iPad with a trackpad reports that it can hover, so the maps used to treat a finger there as a mouse: the tap's emulated hover opened the card, and a county click pinned it. The state and county maps now read each press's pointer type (`onPointerDownCapture`, `hooks/useFingerPress.ts`): for a moment after a finger or pen press they ignore hover, show no card and pin none, as on a phone ([#1277](https://github.com/getcommunityone/open-navigator/issues/1277)). The tap itself still drills the map in place. A mouse on the same device keeps hover cards. Phones and tablets are still recognised by `isTouchOnly()`, as before.

**Changed 11 Dec 2026 ([#3188](https://github.com/getcommunityone/open-navigator/issues/3188)):** every story screen carries `[data-box]` marks so a particle flight has somewhere to land (#1421), and `node web_app/e2e/box-coverage.check.mjs --path "/stories/data-centers?state=GA,/stories/data-centers?state=AL" --width 412` steps through each screen and fails one that shows none. Over time, Concerns and What you can do drew none on a phone. Over time now marks each site dot on its map (one real site each, in its phase) and Concerns marks each count bar (`CountBars`, one real count each); a zero draws nothing, so no box is ever a placeholder. **What you can do** is exempt by an explicit rule in the check (`BOX_EXEMPT`): it is a list of links to real meetings and nonprofits and a place finder, with no counted marks, so any box there would be invented. Add a screen to `BOX_EXEMPT` only with the same reason written beside it.

**Changed 7 Dec 2026 ([#2304](https://github.com/getcommunityone/open-navigator/issues/2304), [#2332](https://github.com/getcommunityone/open-navigator/issues/2332)):** no click, tap or Enter on a story map opens or narrows a story; the map drills in place, like the Data explorer map (owner, on [#1252](https://github.com/getcommunityone/open-navigator/issues/1252)). This replaces the older notes on this page that say a tap or click on a state, county or town opens its story. A state click zooms the map into that state and shows its counties on the same page (`?map_state=XX`, a history push, so Back steps out); the story keeps its own `state` and `city`. Over a state the story doesn't speak for, the bar above the map reads **United States › Alabama** with **Read Alabama's story →**, the only way from the map into that story. A click on a county, or on a town's ring, lists the county's places and meetings under the map; the buttons in that list are the explicit way to narrow the story to a town. This applies on the home cards, the data center story screens and every topic story page.

**Changed 7 Dec 2026 ([#2393](https://github.com/getcommunityone/open-navigator/issues/2393)):** the bar's way back is a clear button, **← Back to the United States map**, followed by the state's name, in place of the "United States ›" breadcrumb word. A drilled state keeps the layer the reader chose: with **Data center locations** picked on the national map (`?layer=sites`), the state opens on its locations street map. While the state's locations load, the map shows a loading state ("Loading data center locations in Washington"), never comment squares in the meantime. If none can be drawn, because none are mapped there or the request failed, the map says "No data center locations are mapped in Washington yet, so the map shows comments." and keeps the layer switch, rather than switching without a word. Logic: `resolveLayer` (`sitesPending`, `pending`, `missing`) and `layerNote` in `web_app/src/components/stance/mapLayer.ts`, tested.

**Changed 7 Dec 2026 ([#2405](https://github.com/getcommunityone/open-navigator/issues/2405)):** a topic offers only its own locations layer. **Data center locations** (`?layer=sites`) shows only on the data-centers map, and **Camera locations** (`?layer=cameras`) only on the cameras map. On any other topic (short-term rentals, for example) the switch doesn't offer them, and a link that carries `?layer=sites` or `?layer=cameras` opens the topic's own comments map instead. Logic: `ownLayer` in `web_app/src/components/stance/mapLayer.ts`, tested; `TopicCountyMap` passes `locationsLayer` to `StoryCountyMap`.

**Changed 9 Dec 2026 ([#2916](https://github.com/getcommunityone/open-navigator/issues/2916)):** there is no cities layer and no town dots on Comments. Where no public comment took a side, the Comments map shades its regions by real meetings on one sequential scale (a state's counties, the states on the national map), light to dark, with a key naming the range (1 to the busiest region's count); a region with no meetings stays plain. Where sides exist, regions keep the for/against colours. Dots appear only on a locations layer (data center sites, cameras, shelters, job centers), which the reader picks with the switch. A town's meetings count toward its county: `GET /api/topics/{id}/places` gives each government in `by_place` a `county_geoid` (a county is its own; a city or town comes from `jurisdiction_county_crosswalk`; a school district or a place the crosswalk lacks has none and is placed by its coordinates). An old `?layer=cities` link opens Comments. Logic: `resolveLayer` in `mapLayer.ts`, `meetingsShade` and `meetingsKey` in `shapeMeasure.ts`, `rollUpCounties` in `countyRollup.ts`, all tested.

**Changed 16 Dec 2026 ([#1918](https://github.com/getcommunityone/open-navigator/issues/1918)):** the state county map tells a county where we record meetings and the topic didn't come up from one we have no recordings from, as the state maps do since #1693. It reads the places API's `recorded_places` (#3202), which it already loads for the share shading, placed on counties the same way as the topic's meetings (`rollUpCounties`). On the Comments layer a county with no recorded meeting is drawn near-white with a grey outline and keyed **No recordings from here yet (outlined)**; its hover line says "no recordings from here yet". A recorded county where the topic never came up keeps the plain fill and says "we record N meetings here; none mention …". The old note ("We can't yet tell them apart by county") shows only while `recorded_places` isn't served, and then no county is drawn as "no recordings". Logic: `countyRecorded` in `utils/coverageCase.ts`, tested with the county map's legend test. While any recorded government has neither a county geoid nor coordinates (so it can't be placed), and for a county whose recorded count is missing, no county is drawn as "no recordings": unknown is never shown as none. The served `recorded_meeting_county` model (#3928) places towns by boundary and can replace this source later.

**Changed 7 Dec 2026 ([#2407](https://github.com/getcommunityone/open-navigator/issues/2407)):** a drill keeps **Comments**. With Comments selected on the national map (the default, or `?layer=comments`), a state where no public comment took a side stays on Comments: the switch shows Comments selected, and the map shows the cities and towns with meetings with the note "No public comments took a side here yet, so the map shows the cities and towns with meetings." It no longer switches to Data center locations (or Camera locations) on its own; those show only when the reader picks them, and a picked locations layer still carries into the state (#2393). Comments is never greyed out in the switch. Logic: `resolveLayer` in `web_app/src/components/stance/mapLayer.ts` and `LayerSwitch.tsx`, tested.

**Changed 7 Dec 2026 ([#2402](https://github.com/getcommunityone/open-navigator/issues/2402)):** the home page's drilled state map looks and moves like the Census explorer's county bubble map. There is no dot grid or dotted background: the state's counties are plain shapes on a light fill, with the neighbouring states as thin outlines. On the cities layer each government with meetings is a filled bubble at its location whose area follows its real meeting count (square-root scale, from `/api/topics/{id}/places` `by_place`); the count shows inside the larger bubbles and on hover or focus, and a key under the map says bubble size means meetings, with the state's own largest count as its top step. On the comments layer a county takes the colour of its side as before, on the same shapes. Going from the national map to a state, and back out, is one eased zoom of about 700 ms (d3 `interpolateZoom`, the Data Explorer's camera) with no step-by-step drawing; under `prefers-reduced-motion` the map just changes. No API change.

**Changed 7 Dec 2026 ([#2420](https://github.com/getcommunityone/open-navigator/issues/2420)):** the home page's data-centers map is one continuous shape map, national to state, like the Data Explorer. Nationally each state is a shape filled by the same reading the waffle of squares used (a state whose squares split by share is split left to right in the same shares). A click flies the camera, in the same SVG, into that state's counties in one eased van Wijk flight of about 700 ms (and back out the same way from "← Back to the United States map"); there is no scaled-up waffle, no cut to a differently styled map and no loading box between. Under `prefers-reduced-motion` the map jumps. The state's data is fetched when the pointer reaches the state. **Same measure at both levels:** a state's colour and its counties' colours come from one rule (`areaMeasure` in `web_app/src/components/home/shapeMeasure.ts`, over the v4 readings in `readingKey.ts`), with county readings from `/api/topics/{id}/places` `by_county` (or, with no row, the sum of the governments placed in the county). The cause of the old mismatch: the national colour is the state's own reading (for example Alabama, 6 of 6 meetings against), but each county was held to the same floor on its own few meetings, so no county could carry a side, and the map fell back to the towns view and "No public comments took a side here yet". Now, where no county can carry a side but the national map coloured the state, the state stays its national colour as one shape and the note says "Across Alabama: …; not yet placed on counties."; the towns view shows only when nothing at all can be coloured. Comments stays selected throughout. A callout card (place, the real count of meetings where the public took a side, its rank among states or, on a county, among the state's counties, and a strip of the ranked values) updates on hover and on drill; a place with no side shows an em dash and no rank. No API change; the live API is older than main and has no `by_county` yet (#2394), so a state there shows as one shape. The county rows' selectors in the e2e checks moved from `rect[data-group]` to `path[data-group]` (#2410).

**Changed 5 Dec 2026 ([#1709](https://github.com/getcommunityone/open-navigator/issues/1709)), from the December outside reviews:** count sentences name the place first and read naturally ("Nationally, 84 meeting agendas name a data center."); the Overview no longer shows the topic question without its answer buttons (it is asked after the record, as above); the Agendas screen has one **Show data table** button and draws each year in its own colour; the Over time year label sits above the map, clear of the sites; the Proposals **By status** blocks pack under the shorter column, leaving no empty area; the Who spoke up key stays above the moving squares; the headline's topic menu lists the same topics, in the same order, as the chip bar; and on a phone the chip strip snaps each chip to the start so no label is cut at the edge.

**Changed 5 Dec 2026 ([#1925](https://github.com/getcommunityone/open-navigator/issues/1925)):** the county meeting list (`meetings-by-place`, #1894) finds a curated topic's meetings by video, through the new `meeting_video_jurisdiction` table (one row per video, with its government), the same attribution the topic maps use. So a county's list now counts the same meetings as the map: Portsmouth, Bristol and Hampton, Virginia, on homelessness give 141 in both, where matching by name gave 146. Since [#1978](https://github.com/getcommunityone/open-navigator/issues/1978) (owner: "like data explorer") a topic story's county click works the same way as the Data Center Story's: it lists the county's meetings on the topic, and the county's towns are buttons that open the town's story (a new history entry, so Back returns).

**Changed 5 Dec 2026 ([#1701](https://github.com/getcommunityone/open-navigator/issues/1701)):** the Over time year label (and "PROJECTED") sits in a taller band above the map and is sized from the frame, so its whole box stays inside the map and off every site, for each state as well as the country. `node web_app/e2e/year-label-frame.check.mjs --base http://localhost:5173 [--states IA,OR] [--sizes 1440x900,390x844]` walks all 50 states and DC at 1440 x 900 and 390 x 844, fails when the label leaves the map box (1px tolerance) or meets a site, and reports a state whose sites never draw as "not loaded". It only reads the page; run it by hand with the app and API up.

**Changed 26 Nov 2026 ([#1229](https://github.com/getcommunityone/open-navigator/issues/1229)):** on a phone nothing on the story maps depends on hover. The owner reported "Once I click on one dot I can't click on a different one" on the live topic story (Android Chrome): in that build the first tap focused the map, the keyboard's starting state (the page's own, Alabama) took the card, and every later tap opened another state's story in place while the Alabama card stayed pinned. #1222 fixed the pinned card; this change finishes the touch rules for all three story maps (the home and topic state box map, the Data Center Overview's national dot map and its county map):

- A tap on a state (or county) shows its card, and a tap on another switches the card, any number of times in any order. A second tap on the state already shown opens its story (narrows the Overview to it); a state with no card opens at once.
- The Overview's national dot map now works the same way on a phone: the first tap on a state with a passage shows its card with a **Show [State] →** button instead of narrowing at once with the card hidden behind the change.
- A card a tap opened closes on its **Close** button (44px tall, named "Close the [State] card" for screen readers, focus returns to the map) or on a tap anywhere outside the map and its card. Scrolling the page does not close it (a touch that turns into a scroll is not a tap). On a device that reports hover but is used with a finger, a tap still acts like a mouse; that is [#1252](https://github.com/getcommunityone/open-navigator/issues/1252). On a desktop the card still follows the mouse and has no Close button; the keyboard (#1146) is unchanged: Tab starts on the page's state, the arrows move, Enter opens and Escape hides.
- Each state's boxes carry `data-state` (the two-letter code). `web_app/e2e/map-taps.check.mjs` taps states A, B, C, B, A, D at Pixel 7 and iPhone 13, checks the card and outline follow each tap, that Close and a tap outside close it, that a second tap opens the story and later taps still switch, does the same on the Overview dot map and the county map after the drill, and checks the keyboard and mouse at 1440×900. Run it against a running app: `node e2e/map-taps.check.mjs --base http://localhost:5173`.

**Changed 27 Nov 2026 ([#1277](https://github.com/getcommunityone/open-navigator/issues/1277)), replacing the #1222 and #1229 tap cards above:** the owner asked for no popup on phones, a desktop card that plays the recording on its own and never covers the map, and a drill-down that is easier to see. This applies to all three story maps: the state box map (home cards and topic stories), and the Data Center Overview's national dot map and county map.

**Changed 5 Dec 2026 ([#1894](https://github.com/getcommunityone/open-navigator/issues/1894)):** a click on a county of a story screen's state map now also lists that county's meetings on the topic, under the town buttons, headed "Meetings in `<County>`". Each is one meeting (date, government, title), linked to its meeting page (at the passage's second when timed, else the recording), with the verbatim passage that matched and its words in `<mark>`, redacted for private names like every snippet. The list is fetched only when a county is clicked, shows the newest three and the rest behind **More**, says "Meetings in `<County>` could not be loaded" on an error, and "No meetings on `<topic>` on record in `<County>`" when there are none. The API takes the governments, not a county: the map already knows which governments are in the county (county governments by geoid, towns by point-in-polygon), so it sends their ids: `GET /api/topics/{topic}/meetings-by-place?state=VA&jurisdiction_ids=id1,id2&limit=20` (`topic` is `data-centers` or a topic id; at most 50 ids; `limit` 1 to 50) returns `{ topic, state_code, available, total, items: [{ meeting_id, jurisdiction_id, jurisdiction_name, meeting_date, meeting_title, url, snippet }] }`, one row per meeting, newest first, `available: false` when the source mart is missing. Data centers read `data_center_meeting_mention` (first passage per meeting). A curated topic reads `topic_transcript_link`, which has no `jurisdiction_id`, so its meetings are matched to the map's governments by state and government name through `topic_place_meeting`; a name two of the topic's governments share in the state is left out rather than guessed, and the list can run a few meetings over the map's count for the same reason. Only the data center story passes the topic to the map today (`meetingsTopic`); the topic story's map drills on a click, so it has no list yet. Helpers are in `web_app/src/components/stance/countyPlaces.ts` (tested).

**Changed 5 Dec 2026 ([#1707](https://github.com/getcommunityone/open-navigator/issues/1707)):** on a story screen's state county map, a click, tap or Enter on a town's ring (or school district's square) narrows the story to that place through the URL (`?state=VA&city=Portsmouth`), so the scope label and the data change together. The by-place rows carry only counts, no meeting list, so no API was added: a click on a county lists the towns and school districts in it that have meetings on record (from the rows already loaded), each a button that narrows to it, and says "No meetings on record in `<County>`" when there are none; a county whose only meetings are its county government's says so in one line, since it names no town to narrow to. Rings are keyboard buttons named for the place, what it is and its count, with a visible focus. School districts are squares, towns are circles, and the key says so. A label that would overlap a higher-priority one (more meetings first) is hidden and shows on hover or focus of its ring.

**Changed 7 Dec 2026 ([#2247](https://github.com/getcommunityone/open-navigator/issues/2247)):**

**Changed 7 Dec 2026 ([#2421](https://github.com/getcommunityone/open-navigator/issues/2421)):** the Question menu keeps the reader's pick. On the home page, the data-centers reading sits idle while another topic's card is shown, so it no longer deletes that topic's `?proposition=` as a slug from another topic. Where `GET /api/topics/{id}/default-proposition` fails (an older API), the pick is still honoured, and a kept slug the map's own question list doesn't name is dropped. Logic: `askedProposition` in `web_app/src/hooks/useTopicReading.tsx`, tested; `HomeDataStories.tsx`.

**Changed 7 Dec 2026 ([#2426](https://github.com/getcommunityone/open-navigator/issues/2426)):** a place picked in the header stays picked when the reader presses Back. A page from before the pick whose address names another place (`?state=`, `?city=`, `?scope=national`) is rewritten to the picked place as it opens, the way a pick rewrites an address; pages opened after the pick, and refreshes, are left alone. Logic: `stickyRewrite` and `useStickyPlace` in `web_app/src/hooks/useStickyPlace.ts` (mounted in `Layout`), tested; the pick time is kept in `sessionStorage` (`place_picked_at`). **Changed 17 Dec 2026 ([#4273](https://github.com/getcommunityone/open-navigator/issues/4273)):** a link, bookmark or typed address always opens with the place it names, even after a pick in the same tab (`entrySeenAt`); before, it was swapped for the picked town.

**Changed 7 Dec 2026 ([#2424](https://github.com/getcommunityone/open-navigator/issues/2424)):** only the data-centers map passes its data center sites on. Before, after viewing data centers for a state, another topic's map of that state (Jobs and workforce, for example) still offered **Data center locations**, because the disabled site query returned its cached answer. Logic: `topicSites` in `web_app/src/components/stance/mapLayer.ts`, tested.

**Changed 8 Dec 2026 ([#2431](https://github.com/getcommunityone/open-navigator/issues/2431)):** the country on every home topic card is the square map again (owner: "all but top level national comments should be square map"), and only a drilled state is shapes. One component, `web_app/src/components/home/HomeStoryMap.tsx`, hands off between the two for `HomeDataStories`, `HomeTopicStoryCard` and `HomeCandidateTopicCard`: a click copies the squares, fades the copy into the country's shapes where it stands (the squares are never scaled up), and the camera flies into the state's counties in about 700 ms (`useFlyingFrame`); Back flies out, then the shapes give way to the squares; reduced motion jumps. Hovering a state warms its counties and places, so no skeleton shows. Counties are colour coded by state on Comments (owner, 8 Dec 2026): a county whose readings reach the rule takes its own colour on the states' scale, and every other county takes its state's national colour, so the map is never blank. The callout card says which, and a note under the map counts them ("8 of 159 counties carry their own reading; the other 151 show Georgia's colour."). The phone small-state row (#1690) is back on the national squares. Nothing else changes: Comments stays the default layer, locations show only when picked, and the Question and Compare controls and the data table stay. #2411 (overlapping town bubbles) stays open: smaller bubbles already draw on top, and no collision nudge is made yet.

**Changed 8 Dec 2026 ([#2433](https://github.com/getcommunityone/open-navigator/issues/2433)):** the state shape map on every home card marks the reader's own town again. With a city in scope (`?state=AL&city=Birmingham` or a saved pick) its county is outlined in dark, its town is ringed, and the key names it ("Birmingham's county"). The mark follows the scope in effect: where the story broadens a city with too few meetings to its state, nothing is marked, and with no city nothing is marked.

**Changed 8 Dec 2026 ([#2411](https://github.com/getcommunityone/open-navigator/issues/2411)):** town bubbles no longer hide one another in dense clusters (Birmingham, Homewood and Hoover in Alabama; the Seattle area in Washington). The larger bubbles are drawn first so the smaller ones sit on top, and a light collision nudge (a few passes, at most 34 pixels, the same every time) pulls overlapping bubbles apart. Sizes still follow the real meeting counts; only the place moves. A bubble that moved farther than its own radius keeps a thin line back to the town's true spot. Both the home state map and the story's Where? map do this.

**Changed 8 Dec 2026 ([#2436](https://github.com/getcommunityone/open-navigator/issues/2436)):** the home state map's town bubbles show their numbers and names again, as the Census-style map in #2402 did. The larger bubbles (about 13 pixels in radius and up) carry their real meeting count inside; towns are named beside their bubble where there is room, with the names kept clear of one another and of the bubbles; hovering or focusing any bubble shows its name and count; and a "Bubble size = meetings" key under the map shows real steps from the state's own counts. Bubble sizes and the nudge are set in screen pixels, so a phone reads the same as a desktop.

**Changed 8 Dec 2026 ([#2439](https://github.com/getcommunityone/open-navigator/issues/2439)):** the home page's data-centers national map has its colours and its Question and Compare menus again. The #2421 change idled the data-centers reading whenever the address named another story, but read no `?topic=` (the default story) as another story too, so the default home page showed a grey, meetings-only map. Logic: `showsOtherStory` in `web_app/src/utils/homeTopic.ts`, tested.

**Changed 8 Dec 2026 ([#2443](https://github.com/getcommunityone/open-navigator/issues/2443)):** when a tall state's map sits beside its notes, the notes column is never narrower than 300 pixels; the map gives up width to make room. In that column the Question label sits above its menu and the menu spans the column, so more of a long question shows (the whole question stays in the tooltip and the summary line).

**Changed 8 Dec 2026 ([#2441](https://github.com/getcommunityone/open-navigator/issues/2441)):** on the home state map, a county with no reading of its own still takes its state's colour (#2432), but now drawn pale (40% strength). Counties with their own reading stay solid, so a state no longer looks all one side when only a handful of its counties were read. The note under the map says how many counties are solid (their own reading) and how many are pale (the state's overall lean).

**Changed 8 Dec 2026 ([#2445](https://github.com/getcommunityone/open-navigator/issues/2445)):** the "Bubble size = meetings" key under the state maps draws circles, matching the round bubbles on the map; the page's square-corner style had turned them into squares.

**Changed 8 Dec 2026 ([#2451](https://github.com/getcommunityone/open-navigator/issues/2451)):** on the home page's state map, the "← Back to the United States map" button stays in view just below the site header while you scroll through the map, instead of scrolling away above the Question and Compare menus.

**Changed 8 Dec 2026 ([#2449](https://github.com/getcommunityone/open-navigator/issues/2449)):** the state county maps use three colours on Comments: a county is green where the public or officials were for, red where against, and one grey where it has meetings but neither side leads (no side, neutral, mixed, or not read yet). A county with no meetings stays light. The graded meeting greys, the plum "no side" and the light "thin" tints are gone from these maps, and the key lists For, Against and Neither. With Compare set to Voting officials, the state map keeps shaded counties instead of falling back to town circles.

**Changed 8 Dec 2026 ([#2141](https://github.com/getcommunityone/open-navigator/issues/2141)):** a side that rests on a small sample is drawn in a **lighter** version of its colour instead of grey (owner: "a lighter version of the color if sample size is small but color"). It applies where every meeting that took a side took the same one, from 1 meeting up to 4 (`LEAN_FLOOR` 1, `POSITION_FLOOR` 5), and also where the API marks the area below its publish floor (`publish_reason: below_floor`). Full colour still needs 5 meetings that took a side in a publishable area. A mix of for and against stays grey, and a "not checked yet" area keeps its hatch. The hover line says "Only a few meetings read, so the colour is lighter." The national, state and county keys add one row, **Lighter: fewer than 5 meetings took a side**. This reverses the full-colour thin sides of #2275 for small samples. In Alabama on data centers, Baldwin, Coffee and Jackson counties now show light red instead of grey. No API change.

**Changed 8 Dec 2026 ([#2456](https://github.com/getcommunityone/open-navigator/issues/2456)):** labels no longer render in all capitals. Kickers, place titles, section headings and tiles (for example "Data story · Homelessness and shelters", "Related state bills", "Eleven to go") are in sentence case with normal letter spacing, and a test fails if the all-caps style comes back. Real abbreviations such as AL, US, ACS and PDF stay as written.

**Changed 8 Dec 2026 ([#2458](https://github.com/getcommunityone/open-navigator/issues/2458)):** a state is the same colour on the national square map and on its drilled map. The drilled map no longer re-bands the state into 40 slices and takes the commonest colour (which turned a for-leaning state plum or grey when no-side or mixed slices outnumbered the sided ones). It reads the same counts the squares are drawn from: green where for leads, red where against leads (60% of the sided readings), grey where neither does, with "Exclude neutral" ticked meaning no-side readings never decide. The counties' pale inherited colour and the neighbouring states use the same reading.

**Changed 8 Dec 2026 ([#2454](https://github.com/getcommunityone/open-navigator/issues/2454)):** a drilled state's "Data center locations" layer, on the home map and the story map, stays on the state's county shapes like every other map: each site is a small diamond by status, and sites close together share a numbered circle. The street map with roads is gone from these maps.

**Changed 9 Dec 2026 ([#2563](https://github.com/getcommunityone/open-navigator/issues/2563)):** on the home page's drilled state, the "Data center locations" layer drills down to street level. The state still opens on its county shapes (#2454). Clicking a numbered circle opens a street map in the same frame, framed on those sites, and clicking a single site opens it at street zoom (17). Every site is a diamond pin coloured by status, the same mark as the key. From zoom 13 each site's name shows beside its pin. From zoom 15 the building outline is drawn for **operating** sites where we matched one (USA Structures, CC BY 4.0). Outlines are fetched one site at a time, only for sites in view and at most 40 new ones per view, never the whole table. Planned and under-construction sites keep their pin only: the building on that spot today is not the data center, and the street map has no room to say so. The site card's satellite view still shows their outline with its explanation. The key gains **Building of an operating site** and the outline credit only once an outline is drawn. **← Back to [State]** returns to the county shapes; another state or layer closes the street map. Leaflet loads only when the street map opens. **Names never overlap (#2812):** when two names would overlap on the street map, the one ranked higher stays (an operating site with a building, then operating, under construction, planned; ties by id) and the other is hidden, its pin staying, until the reader zooms in far enough to give it room. Logic: `web_app/src/components/stance/siteStreet.ts` (tested, `labelsToKeep`); check: path 4 of `node web_app/e2e/locations-drill.check.mjs`.

**Changed 9 Dec 2026 ([#2813](https://github.com/getcommunityone/open-navigator/issues/2813)):** on the street drill, building outlines are amber (`OUTLINE_STROKE`, `OUTLINE_FILL` in `siteStreet.ts`). The site ink at a light fill looked like the base map's own grey buildings. Clicking a pin or a building now opens the site card in the left column instead of a popup: operator, status date, megawatts where the registry has them, and sources. For a site with a matched building, its view from above opens with the outline drawn.

**Changed 9 Dec 2026 ([#2815](https://github.com/getcommunityone/open-navigator/issues/2815)):** a data center site card's **See the building** (or **See it from above** when no building matched) opens a large popup instead of a 200 px map inside the card. The map frames the matched USA Structures outline with room around it, or the point at zoom 18 with no outline. A switch toggles **Satellite** (Esri World Imagery, yellow outline) and **Street map** (OpenStreetMap, amber outline). Beside it: operator, status and date, megawatts where known, county, then **The building**: the match line, "About N sq ft" and "About N m (N ft) tall" from USA Structures, shown only when known, and the credit. It closes on Esc, the × or a click outside, and fills the screen on a phone. From the home street drill, clicking a site with a matched building opens the popup directly. `SiteBuildingDialog.tsx` replaces `SiteSatellite.tsx`.

**Changed 9 Dec 2026 ([#2831](https://github.com/getcommunityone/open-navigator/issues/2831)):** street-drill pins are 24 px diamonds inside a 36 px hit area (they were 14 px), names are 15 px, and numbered circles are at least 36 px (`PIN_SIZE`, `PIN_HIT`, `CLUSTER_MIN` in `siteStreet.ts`). Clicking a pin flies the map to the site at zoom 17 and opens the building popup for every site. Before, only sites with a matched building opened it, and the others only filled the card in the left column, out of view. A site with no matched building (for example AT&T Hoover, Alabama: its reported point is on the road) says "We couldn't match a building to this site" and shows the satellite and street views at the reported point.

**Changed 9 Dec 2026 ([#2845](https://github.com/getcommunityone/open-navigator/issues/2845)):** each data center site is drawn with a mark whose shape says what it is, on the drilled state map, the story county map and the street drill pins: **■ operating, building mapped** (an operating site whose building we matched in USA Structures), **◆ operating** (no building matched), **▲ under construction**, and **◇ planned**. Only operating sites get the square, because the building on a planned or under-construction site's spot isn't the data center yet. The key lists each mark drawn, with its count. Logic: `siteMark`, `MARK_STYLE` and `markPath` in `web_app/src/components/stance/siteMarkers.ts`, and `sitePinHtml` in `siteStreet.ts` (tested).

**Changed 15 Dec 2026 ([#4024](https://github.com/getcommunityone/open-navigator/issues/4024)):** on the street map, a job center or shelter shows its details at its pin: what kind it is, address, phone, website, directions and source. Clicking the pin or its name opens them, and clicking a single one on the state map opens the street map with them already showing. A field the source leaves empty is left out. Data centers keep their building popup.

**Changed 9 Dec 2026 ([#2886](https://github.com/getcommunityone/open-navigator/issues/2886)):** street-drill pins are teardrop map pins, 30 x 40 px, with the tip on the site's point. Each has the status colour, a white edge and a drop shadow, with the site's mark (#2845) in white inside the head; a planned pin is white with an ink edge. The 24 px diamonds got lost among the base map's roads and labels, most of all when zoomed out. The whole pin is the click target, and the name sits beside its head. On the drilled state map and the story county map, single-site marks are 1.5 times bigger (`MARK_SCALE` in `SiteMarks.tsx`) and carry the clusters' shadow.

**Changed 9 Dec 2026 ([#2902](https://github.com/getcommunityone/open-navigator/issues/2902)):** each data center status has its own colour as well as its own mark, on the pins, the state and county maps and the key: **operating, building mapped** is amber (`BUILDING_INK`, the same ink as the building outline), **operating** is slate, **under construction** is blue (`CONSTRUCTION_INK`), and **planned** is white with a slate edge. Before, the first three were two near-identical slate greens, and only the small white mark inside each pin told them apart.

**Changed 8 Dec 2026 ([#2469](https://github.com/getcommunityone/open-navigator/issues/2469)):** when a story steps up a level because the place asked has too few meetings, a line above the headline says so at every width, for example "Tuscaloosa · 2 meetings, too few — showing Alabama". The count is the real count on record, and a link beside it goes up to the whole country. The headline and the line always name the same place, and the address keeps the place the reader chose.

**Changed 8 Dec 2026 ([#2471](https://github.com/getcommunityone/open-navigator/issues/2471)):** the home story map is laid out for a phone. The map starts in the first screen, its key is visible under it, and the Start button sits just below the map instead of floating over it. On a desktop with a state shown, the empty gap above Start is gone. Text on the map controls and key is at least 13 pixels, the arrow in the hint stays with its last word, and the Compare row lines up on a phone.

**Changed 8 Dec 2026 ([#2462](https://github.com/getcommunityone/open-navigator/issues/2462)):** in the story's "What's moving" list, "Watch the meeting" opens a YouTube recording in the page's video preview, at the quoted moment, like the other cards. A link to any other host stays an outside link, marked ↗.

**Changed 8 Dec 2026 ([#2465](https://github.com/getcommunityone/open-navigator/issues/2465)):** the map caption always names teal first. On a question whose action is itself a restriction (clearing an encampment, camping rules), it reads "Teal = against, red = for: … (teal is always the side that protects residents)", so the colours no longer seem to switch between questions.

**Changed 8 Dec 2026 ([#2464](https://github.com/getcommunityone/open-navigator/issues/2464)):** story and tile headlines lead with their conclusion. After a strong public lean, the headline says where a topic is rising fastest ("America's fastest-rising state on short-term rentals is Texas: up 2.4 times on last year.", or for a state "Ohio is talking about short-term rentals more and more: up 80% on last year."), compared as a share of each state's recorded meetings this year and last, and only when both years are on record. Otherwise it names the most or the least: "America's most talkative state on jobs and workforce is South Dakota.", "Ohio talks about pickleball more than any other state" (or "the second most of any state", or "less than any other state"). Titles no longer say "for its population"; the line under the headline keeps the meeting count, the rate per 100,000 residents and "Rates use Census ACS population." The caption-facts API adds `meetings_this_year`, `meetings_last_year`, `recorded_this_year` and `recorded_last_year` to each state, with `this_year` and `last_year` as strings. Rules and thresholds: [Story captions](../development/story-captions.md).

**Changed 8 Dec 2026 ([#2470](https://github.com/getcommunityone/open-navigator/issues/2470)):** the key on the topic maps now has a grey entry labelled "Unknown", so grey states and counties are explained in one word. It sits in the same place on the national, state and county maps.

**Changed 8 Dec 2026 ([#2468](https://github.com/getcommunityone/open-navigator/issues/2468)):** on a drilled state, a county with no reading of its own is now the same grey as "Unknown" in the key, drawn solid with white borders, instead of a pale copy of the state colour. Only counties with their own reading are teal or red. The county of the chosen city (for example Tuscaloosa County) has a dark outline and its name on the map. The state's overall lean stays in the caption and the card text. This replaces the pale state colour from #2441.

**Changed 8 Dec 2026 ([#2472](https://github.com/getcommunityone/open-navigator/issues/2472)):** the topic menu in the headline lists every live story. The 14 biggest topics by meetings come first, as in the header bar, and the rest follow under "More topics", also ordered by meetings, so a story like water fluoridation is no longer missing from the menu.

**Changed 11 Dec 2026 ([#2604](https://github.com/getcommunityone/open-navigator/issues/2604)):** the home headline for a topic story shows at once, with neutral words that need no data ("What America said about traffic safety", with the page's place and the topic's name, and no ⓘ because it states no claim). When the caption facts arrive, the data title replaces it in the same heading, which keeps two lines of height meanwhile so nothing below moves. It was hidden until those facts loaded. Code: `pendingCaption`, `heroCaption` and `heroTitleStyle` in `web_app/src/utils/storyCaption.ts`.

**Changed 8 Dec 2026 ([#2450](https://github.com/getcommunityone/open-navigator/issues/2450)):** picking a county on a story's state map no longer lists its meetings as a long column of text on the right. Its meetings now show one at a time in the card spot beside the map, where the national map's hover card goes (under the map's notes on a phone). The card names the place at the top (the county, then the town or government whose meeting it is). A click on a town's bubble narrows the card to that town's meetings. Clicking the same county or town again moves to the next meeting, and after the last it goes back to the first; the card says "Click [place] again for the next meeting (1 of 14)" ("Tap" on a phone). Previous and Next buttons page too, as do the Left and Right arrow keys while the card has focus and a sideways swipe on a phone; one meeting has no buttons. Each page shows the recording's real YouTube thumbnail when there is one (press it to play in place; no image when there isn't), then who spoke, large, then a big quote mark and the matched passage at reading size (17 px, 16 px on a phone, about six lines, matched words highlighted), then the place, date, meeting title and a link to the meeting page. A line above the card counts the meetings, for example "Etowah County: 14 meetings on community health", adding ", 3 against · 1 for" only when the county's published reading has sides, and "(showing the newest 20)" when the list is cut. Hovering another county still shows that county's own card; the meetings come back when the pointer leaves the map. The card's × or Escape lets the county go. The right panel keeps the county's town buttons. The map hover cards (the home page's national and state maps and the story maps) work the same way: who spoke leads, large; then a big quote mark and a longer passage at reading size (about five lines); and the counts shrink to one small line, "Alabama · 524 meetings". The full counts sentence stays in the line under the map. Who spoke comes from the record's self-introductions (`meeting_passage_speaker`, #1231). Anyone but an official is shown as "First L."; an official keeps their name and role. Where the record names no one, the card says "Speaker not named in the record" in one small line. Related state bills are no longer shown on these map cards, and their labels are no longer in capitals (#2456). `meetings-by-place` items add `youtube_id` (only when the recording's URL is YouTube's), `start_seconds`, `speaker_label` and `speaker_role`. Component: `web_app/src/components/stance/CountyMeetingPager.tsx` (tested).

**Changed 8 Dec 2026 ([#2483](https://github.com/getcommunityone/open-navigator/issues/2483)):** the data center site marks on the maps now respond. Clicking or tapping a numbered circle opens a card in the map's card spot that lists its sites, each with name, operator, status, city and a link to its source, leaving out any field the inventory doesn't hold. A lone diamond opens the same card for its one site. The click stops at the mark, so the county under it is no longer selected or drilled. Hovering a mark shows the card on a desktop; the marks take keyboard focus, and Enter opens the card. This works on the home map, the story county map and the national sites map. Component: `web_app/src/components/stance/SiteMarks.tsx` and `SiteCard.tsx` (tested).

**Changed 8 Dec 2026 ([#2641](https://github.com/getcommunityone/open-navigator/issues/2641)):** on the story's state map, clicking (or Enter on) a numbered site circle zooms the map to that cluster's sites, with 15% padding and a minimum width so two close sites never zoom absurdly far. Marks and the cluster radius shrink with the zoom, so the cluster splits into smaller clusters and then single diamonds. "Back to" the state, then "Zoom out", steps back one level. Sites at one spot (zooming can't split them) open the list card. A lone site's card has "See it from above" (an Esri World Imagery map at zoom 18, loaded only when opened, credited to Esri, Maxar, Earthstar Geographics) and plain Google Maps links for the satellite view and directions; a site with no coordinates gets neither. The zoom is not kept in the URL yet. Building footprints are follow-up [#2642](https://github.com/getcommunityone/open-navigator/issues/2642). The home state map (`StoryStatesMap`) keeps the card-only click for now. Code: `siteMarkers.ts` (zoom math), `siteLinks.ts`, `SiteSatellite.tsx`.

**Changed 8 Dec 2026 ([#2484](https://github.com/getcommunityone/open-navigator/issues/2484)):** the "What happens next" cards now run Coming up, Meetings, Votes, State bills, Ballot measures, News and, for topics with a location source, Cameras (license plate readers) or Data center sites. Ballot measures need a state: at national scope the card says statewide measures are by state. News shows the real count of stories for the place and the newest story's publisher and date. Cameras and data center sites are counted by state only, so with a city in scope the card shows the state's count and names the state, never a city figure. A card with nothing says so ("No statewide measures on data centers in Alabama."), and a failed read says "Could not be loaded right now". On a drilled state the same cards also appear as compact rows (a big number and a short label each) in the map's right-hand place card, where they are easier to see; the strip stays under the map. Each row opens its screen of the story at the same place.

- A town's ring grows with its meetings on record, on a square-root scale so its area follows the count, from half a grid step to 2.4 steps, so the busiest town's ring is several times the area of a quiet one's (#2342). The key reads **Circle: a city or town with meetings (bigger = more meetings)**. The page's own town keeps its larger, dark ring.
- When the national map draws sides, its caption says what the colour means and that a square is not a meeting: "squares fill each state's shape; colour bands show the share of speakers on each side" ("share of meetings leaning each way" on the AI-reading maps; #2264).
- **Changed 7 Dec 2026 (#2275):** the stance maps use only full red ("against"), full green-teal ("for"), plum ("no side") and the meeting greys. There are no lighter tints, which the owner found confusing. Areas where a reading of the meeting found the public mostly against, what officials did where the public didn't comment, and a side that rests on 2 to 4 meetings are all drawn in the full side colour. The hover line and the data table still give each area's counts. The key has no separate pink or light entries, and grey stays off the key (#2122).
- The map's lean headline says "mostly" only when one side has 60% or more. A closer split reads, for example, "More of the public opposed data centers than supported it: 284 of 526 speakers (54%)".
- The phone line under the map reads **Tap a state to open its story, or open the data table below for every state**, because the smallest states are hard to tap.

**Changed 5 Dec 2026 ([#1715](https://github.com/getcommunityone/open-navigator/issues/1715)):** on a topic story's state map the hover card was already drawn in the story's text column (#1768), fully in view at 1694 x 766 and 1440 x 900, but a mouse could not reach its "Open the story" button: crossing any county with no passage on the way replaced the card, and leaving the map hid it after 400 ms. A county with no card of its own now waits 800 ms (`CARD_HOLD_MS` in `web_app/src/components/stance/mapCardHold.ts`) before it replaces the card shown, and reaching the card cancels the wait, so the outline and the card stay on the same county. A county with its own card replaces it at once, and a click on a county still drills. Phones keep no card (#1277). `node web_app/e2e/topic-county-card.check.mjs --base http://localhost:5173 [--path `/stories/guns?state=AL&screen=overview`]` checks both sizes.

**Changed 5 Dec 2026 ([#1907](https://github.com/getcommunityone/open-navigator/issues/1907)):** on a phone the coverage line belongs under the map, with the counts. Since #1874 it sits inside the "How we counted" fold, and that fold had no place in the phone card's order, so it drew above the map. `.story-basis-more` now takes the same place as the paragraph of counts (`web_app/src/pages/HomeV9.tsx`), and `web_app/e2e/map-taps.check.mjs` still expects the line under the map.

- **Phones and tablets** (`(hover: none)` or a coarse pointer): there is no card at all. A tap on a state opens its story at once, or narrows the Overview to it. A tap on a county only outlines it and names its count under the map, because there is no county drill. An always-visible line under the map reads **Tap a state to open its story**. The Close button and the tap-outside-to-close code are gone.
- **Phone layout of the home story ([#1690](https://github.com/getcommunityone/open-navigator/issues/1690)).** Under 768px the home story card is one column in this order: the eyebrow, the headline, the map, then the subhead, the paragraph of counts and the recording-coverage line, the **Start** button and the drill hint. At 390 × 844 the whole map is inside the first screen with the headline above it. The paragraph's words and numbers are the same as before, only moved. The **Start** button stays at the bottom of the window while the card is on screen, on a plain backdrop the width of the card, so no text shows beside it. At 768px and wider nothing moves. The document's order is the drawn order ([#1763](https://github.com/getcommunityone/open-navigator/issues/1763)): headline, map with its small-state control, then the paragraph, **Start** and the hint, so Tab and a screen reader follow the screen. The three home cards (`HomeDataStories`, `HomeTopicStoryCard`, `HomeCandidateTopicCard`) place the map through `HomeStoryCardBody`, which reads the under-768px query on the first render, so the map is built once. Under the map's legend, one button (44px tall) reads **States that are small on this map**, closed at first. It opens a list with one button for each state whose squares, as drawn, are under 24px wide or tall together: the squares are what a finger has to hit, so they are what is measured, not the state's outline. `stateBoxesFromSquares` and `smallStateCodes` (`web_app/src/components/home/smallStates.ts`) work the list out from the map's drawn width, which is measured in the page, so a wider phone lists fewer states: about 17 on a 390px phone (Hawaii's three squares among them) and about 29 on a 360px one, measured December 4, 2026. The counts follow the data, because a state with no meetings is drawn smaller. A button does what a tap on the state does: it opens the state's story at once. Check: `node e2e/map-taps.check.mjs --only phone1690` (run by hand, with the app running).
- **Desktop hover:** hovering a state outlines the whole state in a dark line, mutes the others, anchors a non-blocking teal **`<State> · Click to drill down →`** pill right beside the state on the map ([#1360](https://github.com/getcommunityone/open-navigator/issues/1360)), highlights the drill-down prompt under the map, and shows one card **beside the map, never over it**. On the home page the card fills the slot in the left text column under **Start the … story** (in place of "Pick a state on the map to open its story."), and the slot keeps its height so the page doesn't jump. On the story pages it sits at the lower left of the screen's text column, beside the map, above the Back and Next row (a story screen keeps one place for it, and a phone has none). The card never follows the cursor. It is person-first: first the meeting's recording, embedded from `youtube-nocookie.com`, playing **muted from the quoted moment** with YouTube's own controls and no play-button overlay (`autoplay=1&mute=1&start=<s>&playsinline=1&controls=1`). Then come the verbatim highlighted quote, a role chip and a position chip, the speaker's name as served when one is on record ("First L." for a resident), then the meeting · place · date, the **Public: …** line, and a teal **Click [State] to open its story →** button pill, which goes where a click on the state goes. **Above the quote the card carries the state's counts** ([#1691](https://github.com/getcommunityone/open-navigator/issues/1691)): the meetings where the topic came up and how the public leaned, as plain text in the very same words and numbers as the line under the map (one helper, `stateCountsLine`, builds both, and the keyboard's announcement). The numbers come from the data the map already holds, nothing is fetched on hover, and an empty side is left out rather than shown as 0. A state with meetings and no quote still gets a card: its counts and the **Click [State] to open its story →** button, with no empty quote, chip or name. The speakers counted by hand and the reading of the meeting are two measures: when the line has a reading to state ("The public mostly opposed in 1 meeting.") it does not also say "no stance on record". A card never opens with "no meetings on record" above a meeting's own words: with no counted meeting the card has no counts line. On the home page the line under the map stays, and the card is in the text column. On the story's Overview the card is drawn beside the map, and while a state's card shows the line under the map is taken out of sight (it stays in the document) and the sentence is printed once, at the top of the card. The helper lives in `web_app/src/components/home/stateCountsLine.ts`. The county map's card does not carry the line yet. The card is wholly inside the window at 1280 x 720, 1440 x 900 and 1694 x 766 ([#1738](https://github.com/getcommunityone/open-navigator/issues/1738), [#1768](https://github.com/getcommunityone/open-navigator/issues/1768)). When the record has no speaker the card shows none and adds no "In the meeting" filler. A passage with no video id shows the quote without a player. The AI summary and the meeting-analysis link are left off this card to keep it small (the Meetings screens still link the analysis).
- **County map card ([#1706](https://github.com/getcommunityone/open-navigator/issues/1706), [#1768](https://github.com/getcommunityone/open-navigator/issues/1768)).** On a story screen the map's hover card is drawn beside the map, at the lower left, in the screen's text column (`.stance-card-slot`, a place `StoryScreenFrame` keeps after the column's text and hands to the maps through `useMapCardSlot`). It is the same for all three maps: a county or a town on a state's map, a state on the national Overview map, and a state on a topic story's map. It never covers the map. The card grows upward from just above the Back and Next row and covers the column's text only while it is shown. With reduced motion the place sticks to the bottom of the screen's own scroll area, so the card is in view while the pointer is on the map. A tall card scrolls inside itself (at most 420px or 55% of the window's height) and never runs under the story's top bar. A phone has no card and no place for one. The home page gives the maps its own place in its text column, and that is unchanged. On a state's map where a click doesn't drill (the data center story's state view), a click on a county or one of its town rings, or Enter on the focused county, keeps its card open after the pointer leaves the map; it stays until another county is clicked, its **Close** button (top right of the card, drawn only on a kept card) is pressed, or Escape is pressed, and its link and recording take clicks. Escape with focus inside the kept card closes it too, puts focus back on the map and leaves the story open. The card comes right after the map in the Tab order. Hovering another county shows its card meanwhile and the kept one returns when the pointer leaves. Escape closes the kept card and leaves the story open. Pages that drill (the home page, the topic stories) keep click and Enter as the drill. A kept card is cleared when the state or its data changes. Leaving a map hides a card that is not kept open after a moment, so the pointer can reach its link. The pill is not drawn on a single state's outline (the map is that state, and the card and the line under it offer the same click), and its size is capped to the map's width ([#1811](https://github.com/getcommunityone/open-navigator/issues/1811)). A click focuses the map (it is one tab stop) but draws no outline around it; the teal ring is shown for keyboard focus only ([#1806](https://github.com/getcommunityone/open-navigator/issues/1806)).
- **One player at a time, switching across a state's meetings ([#1357](https://github.com/getcommunityone/open-navigator/issues/1357)).** Hovering across different stance bands or zones within the same state walks through that state's real speaker and meeting passages (named speakers first, matching the hovered stance band when available) via contiguous zones (`web_app/src/utils/mapQuote.ts`), so small pointer moves within one meeting's zone keep its video playing while moving to another band or part of the state swaps cleanly to another meeting. Topic maps request `GET /api/topics/{id}/states?quotes_per_state=3` (default `1` unchanged) so non-data-center stories also carry multiple distinct meetings per state. Moving to another state swaps the card, and leaving the map removes it after a short pause long enough to reach its link; moving onto the card keeps it. Nothing loads from YouTube on a phone, before a hover, or from keyboard focus.
- **Reduced motion / data saving:** with `prefers-reduced-motion: reduce`, `prefers-reduced-data: reduce` or the Save-Data hint, the card shows the recording's still image with a play button, and nothing autoplays.
- **No "(AI reading)" in visible labels.** The map captions, hover lines, legend and table headers no longer say "AI reading" (owner); the note under **How to read this map** still says each meeting is read by a classifier from its transcript.
- **Keyboard:** Tab focuses the map, the arrows move between states with the same outline and card, and Enter opens the state (narrows the Overview). From keyboard focus the video does **not** autoplay; the card shows the still image and a play button, which Tab reaches and Enter/Space plays in the card. Tab from the map goes to the card, which comes next in the Tab order. Escape hides the card.
- `web_app/e2e/map-taps.check.mjs` now checks this behaviour. At Pixel 7 and iPhone 13: the hint shows, a tap opens the state's story with no card, and a county tap lights only that county. At 1440×900: hover gives one card that does not overlap the map, whose iframe `src` has `autoplay=1&mute=1`, the state lit and outlined, the video swapping between states and gone on leaving; keyboard focus does not autoplay; Enter, a click on a state (Alabama on `/` opens the Alabama story) and the card's link drill. Run it with `node e2e/map-taps.check.mjs --base http://localhost:5173`. `web_app/e2e/hover-counts.check.mjs` checks the counts line on the home map and the Overview map: three hovered states, the line equal to the start of the line under the map, before the quote, a card for a state with no quote, no `/api/` request on hover, no overlap with the map, and the same line from the keyboard.

### Which place a story speaks for (#1285)

Owner, 27 Nov 2026: with Tuscaloosa, AL chosen, the Overview said "A data center came up in 2 meetings in Tuscaloosa, Alabama" over the whole Alabama map, and the home map stayed national.

- **5 meetings or more for a place of its own.** `resolveStoryScope` (`web_app/src/utils/resolveStoryScope.ts`, threshold `MIN_SCOPE_MEETINGS = 5`) steps up one level at a time, city → county → state → national, to the first level with 5 or more meetings on the topic. It says why in plain words, for example "Tuscaloosa has only 2 meetings on data centers, too few to call. County counts aren't on record for this topic, so this shows Alabama (71 meetings)."
- **The county step, for data centers ([#1321](https://github.com/getcommunityone/open-navigator/issues/1321)).** A thin
  city's county comes from the city's coordinates on record, or the saved location's county when you picked the city by
  ZIP. Its meetings are the county government's plus those of every place inside it. Example: "Homewood has only 3
  meetings on data centers, too few to call, so this shows Jefferson County (14 meetings)." The data-center endpoints
  accept `county_geoid` ([#1323](https://github.com/getcommunityone/open-navigator/issues/1323)), and the story label
  is "Jefferson County, Alabama". When the county can't be found, it says "Its county isn't on record". Other topics
  have no county grain and skip the step.
- **Where the counts come from.** City and state counts come from `GET /api/topics/{topic}/caption-facts` (`meetings` for the city, `states[]` for the state). A county scope passes `county_geoid` and reads the county's own `meetings`.
- **What follows the level.** The hook `useStoryScope` (`web_app/src/hooks/useStoryScope.ts`) applies the rule on the home hero (data centers and topic cards) and on the story pages (`DataStory`, `TopicStory`). The headline, the counts, the quotes and the map then use that level. The URL keeps the reader's choice (`?state=AL&city=Tuscaloosa`). The home subtitle gives the reason. On a story page the reason sits on one line in the sticky bar under the headline.
- **The home map zooms to the place.** With a state or city in effect, the home map draws only that state, on a finer grid. The asked city is marked at the coordinate its meeting record holds (`latitude`/`longitude` on `GET /api/data-centers/meeting-mentions?state=` place counts). When no coordinate is on record, the map says "No map location on record for `<city>`." and draws no guessed pin. With National in effect it is the full US map again.
- **One click back to National.** Next to the header's place pill, **× National** resets the scope in the URL, and the label, the map and the data go national together. It shows on a desktop; on a phone the header's place toggle has a National side instead. On a story page it drops `?state=&city=`. On home, where the place is the reader's town, it adds `?scope=national`, and the header then reads "National · Use Tuscaloosa, AL", one click back.
- **Plain subtitle.** When a city's title is the wider place's because too few meetings took a side, the line under it reads "Tuscaloosa, Alabama hasn't had enough public comment on data centers to call. Showing America."
- **No "AI reading" label** on the home topic-strip tiles.
- `web_app/e2e/place-scope.check.mjs` checks the zoom, the pin, the reason, "× National" and the story note at 1440×900 and Pixel 7.

### How a city scope is matched (#1171)

A city scope (`?state=AL&city=Tuscaloosa`) matches the government's whole name, ignoring case and a "City of" or
trailing "city" style word. It used to match any name that contained the city, so Tuscaloosa also counted "Tuscaloosa
County" and Lancaster also counted "Lancaster County", while the scope label named only the city. Now both sides are
normalized and compared whole (`core_lib.text.normalize_place_name` and `place_name_sql`, the same rule #946 gave the
data-center story endpoints), on the topic story endpoints (`/api/topics`, `meetings`, `decisions`, `caption-facts`, `companies`), the timeline and the
year-over-year view. A county or school district is reached by its own name. The endpoints' `city` parameter and its
meaning (a city or town name, with `state`) are unchanged.

### The home map at a state or city (#1307)

Owner, 27 Nov 2026, on `/?state=AL&city=Tuscaloosa` after #1285: "The Alabama map should match the drill-down one; I have no clue what this is." The zoomed home map was the national box grid cropped to the state, every box the same colour.

- **Data centers.** With home scoped to a state, or to a city that resolves to its state, the hero map is the story Overview's own state map (`StoryCountyMap`, reused, with `chrome={false}` so the map picker stays off the hero, [#1374](https://github.com/getcommunityone/open-navigator/issues/1374)). It shows the state's counties and the meeting towns as labelled rings, from `GET /api/data-centers/meeting-mentions?state=` (`counts.by_place`, `items`). The chosen city's ring is bold and dark and its label bold teal, and its county stands out. For tall states on wide layouts, only the legend sits beside the home map. It uses one fifth of the available sidebar width, with a 112 px minimum for readable labels. The chart title, its supporting figures and the scope caption sit above the map. Narrow layouts stack the figure.
- **Hover and click.** On a desktop, hovering a county shows its card in the slot under **Start the … story** (the hint reads "Pick a county or a town on the map to open its story."). Clicking a county, or a town ring, opens the Data Center Story at that state, at the county's town with the most meetings on record, or at the ring's town (`/stories/data-centers?state=AL&city=Auburn`). Enter does the same from the keyboard. On a phone a tap drills.
- **County comment colors.** The Data centers map sorts each public comment found in a meeting's captions by its words (words of support, words of opposition, or neither), where it has them. A county's color bands count every such comment, with a gray band for the ones that fit neither. The line under the map, the quote card and the data table give the counts for each government, beside what officials did as read from the meetings. Purple marks a county where only officials' position is known. The table gives the direction of that position.
- **Four colours on a state's map ([#1835](https://github.com/getcommunityone/open-navigator/issues/1835)).** The owner found the map hard to read (December 4, 2026). A state's county map now uses four categories: **Against**, **For**, **Neutral** (both sides or no side), and **Came up at meetings, no side known** in the grey ramp by meeting count, plus the circle for a town with meetings and **No meetings found**. Counted speakers, public comments sorted by their words, and a reading of a meeting that found the public mostly against share the colour of the side they show; a county where only officials' position is known is grey, and the data table gives it. Every circle is labelled with its town where there is room (beside it, then above or below), at 13px or more; county names show in the line under the map on hover. The empty colour reads **Not in the meetings we have recorded**, since no meeting in our recordings is not the same as none held (owner, December 4, 2026). The notes on how the colours are made sit in **How to read this map · data table**. This replaces the eight-entry key described below.
- **The key's words ([#1769](https://github.com/getcommunityone/open-navigator/issues/1769)).** The key, the line under the map and the note are written for a reader who doesn't know how the data is made: no "captions", "cue", "stance on record" or "classifier". The strings are in `web_app/src/components/stance/countyMapWords.ts` and are held by tests.

  | What is drawn | The key says |
  |---|---|
  | Comments whose words were words of support | Public comments with words of support |
  | Comments whose words were words of opposition | Public comments with words of opposition |
  | Comments that fit neither | Other public comments |
  | A county or state with no counted speaker where a reading of a meeting found the public mostly against | The public was mostly against at a meeting |
  | A county where only officials' position was read | Only officials' position is known (see the table) |
  | The grey ramp | Came up at meetings, no side known (darker = more meetings) |
  | A ring on a city, town or school district | Circle: a city, town or school district with meetings |
  | The empty color | No meetings found |

  The line under the map names only what was found, so it states no 0: "Marshall County: 10 meetings (Arab 7, Douglas 3). Douglas: 1 public comment, with no clear side. Officials' position is not known." The note says the one thing a reader has to know to read the colors: a comment is sorted by its words and can be about a project, a limit or another proposal, so a color shows the comment's tone, not a count of who is for or against data centers. The home map and the national Overview map use the same words for the entries they share.

- **Topic cards.** **Changed 27 Nov 2026 ([#1349](https://github.com/getcommunityone/open-navigator/issues/1349)):** a state-scoped topic card now draws the same county map as data centers (see [The topic county map](#the-topic-county-map-1349)), also with the map picker hidden on home ([#1374](https://github.com/getcommunityone/open-navigator/issues/1374)). Clicking a county, or a town ring, opens the topic story at that town (`/stories/water-fluoridation?state=AL&city=Fairhope`). The state's outline, with "These meetings aren't mapped by county or town yet, so the state is drawn as its outline.", is kept only when none of the state's meetings can be placed or the place counts can't be loaded.
- `StoryCountyMap` gains two optional props for this, `cardSlot` and `onDrill`. Without them it behaves as before on the story pages.

### A map with no sides is grey ([#1818](https://github.com/getcommunityone/open-navigator/issues/1818))

Where no reading of which side the public took exists for a topic (Animal shelters, for example), the maps draw each state, and the national story map each dot, in the grey ramp by its real meeting count, darker for more meetings, with the key "Meetings where [topic] came up (darker = more meetings)". Before, the home map painted every state with meetings one solid teal, the colour that means "spoke for" on every other map (the owner, December 4, 2026: "should default to gray not green this is confusing"). Teal appears only where a side is known.

### A quiet state, and a state we don't record (#1693)

Changed 5 Dec 2026 (#1693): the state maps (the home map and the story's Overview map) no longer draw "no meeting on this topic" as one thing. A state with no meeting on the topic is told apart by how many meetings we record from it: where we record some, it keeps the quiet grey and the key says "We record meetings here; this didn't come up"; where we record none, its boxes are an empty outline and the key says "No recordings from here yet (empty outline)". An outline, not a lighter fill, so missing coverage can't read as a low count. The hover line and the keyboard's announcement say which: "Utah: we record 1,200 meetings here; none mention `<topic>`." or "`<State>`: no recordings from here yet." A state with meetings on the topic is drawn as before. The counts come from one request, `GET /api/coverage/recorded-meetings/by-state` (one row per state with a recorded meeting, from `recorded_meeting_year`; a state absent from it has none recorded); while that request is pending or fails, or answers `available: false`, a state is drawn as before, never as "no recordings", and the key shows only the entries that are drawn. Today every state on the map has recordings, so the outline appears only if a state has none. The county map can't tell the two apart yet (the endpoint returns one total per state or city, not per county): its key keeps one entry, "Not in the meetings we have recorded", and a note under it says an empty county may be either. Per-county coverage needs an API field and a dbt model with that grain. Logic is `utils/coverageCase.ts` (tested).

### How the maps load (#1328)

Owner, 27 Nov 2026, on the Data Center Overview for Georgia: "it might be flashing stats in map before the map shows because of loading time; need this to be more elegant." Before this change the Overview showed the year-over-year chart and the counts in the map's place while the state's county shapes loaded, then pushed them down when the map arrived.

- **One quiet box first.** Every story and home map (the home hero, `StoryStatesMap`, `StoryDotMap`, `StoryCountyMap`) holds its final size while it loads: the national frame, or the state's own shape box from the cached state shapes (`useStateAspect`). It is a soft shimmer with no numbers, caption, legend or card (`MapSkeleton`).
- **Waiting for both shapes and data.** On the Overview, the map, the year-over-year chart and the counts wait for this scope's place counts and the map's shapes. They then arrive together in one 200 ms fade (none under reduced motion). No other scope's map or counts show first.
- **The national map also waits for its colors ([#1801](https://github.com/getcommunityone/open-navigator/issues/1801)).** The national Overview map is colored by the speakers' counts by state, which come from a second request (`GET /api/data-centers/positions`). The quiet box stays until that request has answered or failed, so the first map a reader sees has its final colors and key. Before, the map was drawn while the request was on its way, with every state in the teal of "meetings only", and was then redrawn in the speakers' colors (the owner, December 4, 2026: "national map flashed all green before filling in colors"). If the request fails, the map is drawn with meetings only. A state's map does not use this request and is unchanged. The home page's national map and a topic story's map had the same fault and wait the same way (`stanceLoading` on `StoryStatesMap`).
- **Slow or failed.** After 2.5 seconds the box says what it is loading ("Loading Georgia's meetings…"). On an error it says at once "The map could not be loaded right now." with **Try again**. Every loading state follows the same rule: [Loading states](../development/loading-states.md) (#3687).
- **Prefetch.** The county shapes are fetched on the first hover of the national maps, so a state's map is ready when it is picked.
- **Measured.** Playwright with 1.5 s delays on the API and the map shapes, at 1440 and Pixel 7, on `/stories/data-centers?state=GA` and `/?state=GA`. Before, the Overview showed the comparison chart and counts for about 2 s before the map. After, it shows only the skeleton, then the map with its counts.

### A state's view while it loads, and the key in view (#1708)

- **Pending, failed, loaded.** `placePhase` (`web_app/src/utils/placePhase.ts`) decides which, from the meeting counts the headline is built from: *pending* while they are on their way, *failed* when they could not be loaded, *loaded* once they are in. Only a loaded place can be said to have none: "No meeting records are available for this place." is never shown for a pending or a failed place. A failed place reads "The records could not be loaded right now."
- **While a place is pending** the Overview headline and the story's title bar read **Loading Texas…** (the title bar keeps its place control, so the reader can change place or back out), the map area is the skeleton for the state's shape, and nothing worded for the last place stands on the screen: not its points, counts, question line, or the note on why a wider place was shown.
- **The address leads the page by one transition.** When `?state=` changes, the address is written at once and the page follows when React has drawn the new view (react-router 7 applies the change as a transition): 0.4 to 0.9 seconds in Chromium, Firefox and the WebKit test build, measured December 4, 2026. In that moment the last place's label and numbers still stand together. The story also keeps its last settled place until the new level is known (#1564); the Overview says it is loading the asked place meanwhile.
- **A state's list holds only the state's numbers.** A point the state has no figure for falls back to the country's; it is set apart under the heading **Across the U.S.** (`splitHeroPoints`), without its "Nationally:" lead, and never inline in the state's own numbered list.
- **The key is read with the map (desktop, 768px and wider).** The colour key moves above the national map and above a wide state's map, and the national map is capped by the window's height (`calc(100svh - 380px)`, 280px at least), so at 1694 x 766 and 1440 x 900 the key and the map are both on screen. A tall state keeps its key beside the map. Phones are unchanged.
- **Checked by** `web_app/e2e/state-view.check.mjs` (run by hand against a running app, `--browser chromium|firefox|webkit`). The page records itself on every frame, so the timings are the page's own. It covers the country to a state, one state to another, and a refused request.

### Which meeting a map card quotes (#1230)

**Changed 26 Nov 2026 ([#1230](https://github.com/getcommunityone/open-navigator/issues/1230)).** The owner did not believe
the Alabama guns card: it quoted "Full Steve Carter Interview" (Athens, Sep 8, 2026), a passage that only says
"firearms" and comes from an interview, not a public meeting. Map cards used to quote each state's **newest** keyword
passage. They now quote it this way, server-side:

1. **Only real public meetings.** A recording Jev read as `government_other` (media briefings, ceremonies, academy
   graduations, interviews) or `not_government` (podcasts, news shows, streams) is never quoted. The reading is Jev's
   existing `meeting_kind` (transcript screen first, else the title-and-description screen), published per quoted
   recording as `public.meeting_video_kind`. A recording Jev never screened is still quoted, after the screened meetings,
   so no state loses its card for being unscreened. Title patterns ("Interview", "Candidate") were measured and not used:
   they also catch real meetings such as "City Council Special Meeting - Candidate Interviews". On the local warehouse
   (26 Nov 2026) the rule drops 131 of 18,045 topic-linked recordings and 56 of 1,859 data-center recordings; for
   Alabama guns, 12 of 386 (Montgomery police and mayor media briefings, a police academy graduation, the Athens
   interview, a podcast and a game stream). Jev has not screened 11,971 topic-linked recordings yet.
   **Changed 5 Dec 2026 ([#1241](https://github.com/getcommunityone/open-navigator/issues/1241)):** the same rule now
   filters `int_transcript_keyword_topic` in dbt (reading `stg_jev__video_meeting_kind`, the source of
   `public.meeting_video_kind`), so `topic_transcript_link`, `browse_*_transcript_count`, captions, maps and lists all
   exclude recordings where `meeting_video_kind.is_public_meeting` is false, while keeping unscreened recordings
   conservatively.
   **Speaker quotes too (#1246, 6 Dec 2026).** The home data-center map shows speakers' own words (`GET /api/data-centers/positions`, the counted public comments and the caption-shape fallback) before these passages. Those quotes follow the same gate: a recording Jev read as not a public meeting is never quoted, an unscreened one is kept. On a serving copy without `meeting_video_kind` they are quoted ungated, as before.
2. **Meetings where the public took a side first.** Topic stories (`GET /api/topics/{id}/states`, `newest`) pick, per
   state, the newest meeting where `topic_meeting_lean` reads the public as mostly opposed, mostly supportive or mixed;
   only when the state has none, its other meetings (screened meetings first), newest first. Each pick carries
   `public_stance` (`against`, `for`, `split`, `silent` or null, with the map's 0.7 threshold). The home data-center map
   and the Data Center Story's national map ask `GET /api/data-centers/meeting-mentions?quotes_per_state=3`: one passage
   per meeting, meetings where the public mostly opposed first (the only lean the maps serve), then newest. Counts are
   unchanged. Speakers' own words still come first on the home map.
3. **The card says where the public stood.** Under "In the meeting · `<title>`" a short line reads "Public: " and the
   topic's own position words from `web_app/src/utils/topicPositions.ts` (its "against", "for" or "Both sides spoke" label, so a
   topic reworded there is reworded on the card too), or, when the reading found the public didn't speak on it, "Mentions
   `<topic>`; no public stance in this meeting". A meeting not read yet gets only "Mentions `<topic>`", with no claim
   about the public. A data-center passage (the home map and, since [#1265](https://github.com/getcommunityone/open-navigator/issues/1265), the Data Center Story's national and county maps) gets its "against" words or the no-stance line,
   and no line for the audit-only supported or mixed readings. The line never says "AI reading".

The quote stays a verbatim excerpt with the matched words marked, with the meeting title, date, place and recording
link. With the change the guns cards read: Alabama, Calera City Council, Feb 2, 2026 ("…where people are able to carry
firearms", public opposed); Texas, El Paso City Council, May 23, 2023 (split); California, Santa Monica City Council,
Aug 22, 2023, on a retail firearm sales ordinance (split). A serving copy without `meeting_video_kind` falls back to the
newest passage.

### What a meeting quote card shows (#1124)

A meeting passage's card on the story maps (the national dot map, the state's county map and the home map) adds three things from the record, each left out when the record has nothing ([#1124](https://github.com/getcommunityone/open-navigator/issues/1124)):

- **AI summary.** The meeting's own AI summary (`event_meeting.meeting_summary`), labelled "AI summary" and clamped to about three lines. It is shown as plain, escaped text. A meeting with no summary shows no block.
- **Open the meeting analysis →.** A link to the meeting page (`/meetings/<event_meeting_id>`), which has "How this summary was made". The link keeps the story's scope (`?state=&city=`). A recording that is not in `event_meeting` has no link.
- **The speaker, only when on record.** The card names a speaker as "First L.", with the recorded role, only when a counted public comment from the same meeting (`data_center_public_comment`) has a name and its whole verbatim quote (20 characters or more) is inside the passage's excerpt. If two different speakers match, no name is shown. There is no guess from timing. Otherwise the card keeps "In the meeting · `<title>`". The API also shortens any fuller name to "First L." (AGENTS.md, Privacy). **Changed 26 Nov 2026 ([#1231](https://github.com/getcommunityone/open-navigator/issues/1231)):** where no counted comment names the passage, the card names the person who introduced themselves just before it in the same recording ("my name is …", "I'm … and I live …", the chair's "our next speaker is …"). The match is the nearest introduction within about three minutes of speech, and both fragments of the excerpt must fall under it. An official of the meeting's own government is shown by name and title. Everyone else is "First L.", with the role "Resident" only when they said they live here. Speakers who say they are a student or under 18, and residents at school board meetings, get no name. No model is used. Method and limits: [Speaker names from self-introductions](../development/speaker-names-from-self-introductions.md).

The fields come from `GET /api/data-centers/meeting-mentions` as nullable `meeting_summary`, `meeting_url`, `speaker_display_name` and `speaker_role`. Each lookup is optional, so a database without `event_meeting` or `data_center_public_comment` leaves them null and the passages are still served. On the local warehouse (2026-11-26), 645 of 6,323 passages have a summary and 647 have a meeting page. Only 3 passages have a named speaker, because the public comment mart has 29 named comments and none of them has a timestamp. No transcript segment in `event_documents` carries a diarized speaker. More names need diarized transcripts (WhisperX speaker turns at each passage's start) or timed public comments.

**Added 15 Dec 2026 ([#2457](https://github.com/getcommunityone/open-navigator/issues/2457)): why a speaker is read as for or against.** When a passage is named from a counted public comment (the first case above), the card also shows that speaker's side as the position chip and, under it, one line: "Against, because: “…”" (or "For, because:"). The words are that comment's own `stance_evidence`, verbatim from the transcript (25 words or fewer), the same quote that tied the passage to the speaker. A question or a neutral comment has no reason line. If the speaker's matched comments disagree, or the record has no side, neither the chip nor the line is shown; if it has a side but no words, the chip shows and the line is left out. No reason is ever written for them. A speaker named only from a self-introduction has no recorded side, so their card shows neither. The API carries them as nullable `speaker_stance` and `stance_evidence` on `GET /api/data-centers/meeting-mentions`. The topic stories' passages (`/api/topics/{id}/meetings`) don't have a side for each speaker yet, so they don't show the line.

## Which topics get a story

A story or a challenge needs meeting recordings or transcripts behind it. Figure-only data, such as census measures, is shown under Explore.

Every curated topic with at least one linked meeting has a live story at `/stories/<query_id>` ([#1133](https://github.com/getcommunityone/open-navigator/issues/1133)). The list is read at runtime from `GET /api/topics` (curated topics with a meeting count above 0, `utils/topicStories.ts`), so a topic added later goes live with no code change. `/stories/data-centers` stays on the Data Center Story (`DataStory`); every other slug is told by `TopicStory`, screen by screen in the same format as the Data Center Story since [#1224](https://github.com/getcommunityone/open-navigator/issues/1224) (see [Topic stories, screen by screen](#topic-stories-screen-by-screen-1224)); the map's quote for each state is a public meeting where the public took a side when there is one ([#1230](https://github.com/getcommunityone/open-navigator/issues/1230)). The home hero’s headline topic picker switches the card and keeps the place. Header and search popup pills offer another way to discover topics. Flock and license plate readers share one topic. At the end of a story, **Next story** walks the live stories in the same order as the home Browse topics strip and the `/stories` list: data centers, then the curated topics in the strip's fixed order, then any other live topic. The story pages' topic picker and the header's story pills use that order too. One helper decides it, `liveStoryOrder` in `web_app/src/utils/storyIndex.ts` ([#1220](https://github.com/getcommunityone/open-navigator/issues/1220)); before, Next story ordered topic stories by national meetings, so it could skip past the card that came next on the list. Within a story, a screen whose figures are not from recordings or transcripts (for the Data Center Story, sites on record and projects on record) is marked "For context" with its source named, and is never the story's headline claim. The opener's large counts lead with the transcript-based ones and show counts from other sources after them with their source.

Every topic story's map is the home box map with the same four-entry legend ([#1127](https://github.com/getcommunityone/open-navigator/issues/1127)). For topics other than data centers the colours come from the **AI reading of meetings** (`topic_meeting_lean`, [#1126](https://github.com/getcommunityone/open-navigator/issues/1126)), served by `GET /api/topics/{topic_id}/state-map` as distinct meetings per state, in each topic's own words since [#1200](https://github.com/getcommunityone/open-navigator/issues/1200): against (muted red, e.g. **Want limits on short-term rentals**, **Opposed the gun proposal**, **Against the courts**), for (teal, e.g. **Want to allow short-term rentals**, **Backed the gun proposal**, **For the courts**), **Split** (plum: the public spoke but was divided, or the AI could not tell which way) and **No AI reading yet, or the public didn't speak on it** (grey, darker = more meetings). The note under the map says what "for" means for the topic, and the data table adds a **Public didn't speak on it** column. A state's boxes are split in bands by those meeting counts, never by counted speakers, and the caption, hover card and data table say "N meetings", with no "AI reading" sentence text (#1236). Until the reading exists for a topic, the endpoint answers `available: false` and the map is grey with the note "These meetings have not been read yet; states show meetings only"; a failed request leaves the plain meetings map and claims no stance. Choosing a state (`?state=`) highlights it on the national map and narrows the whole story to it. At a state, the Overview draws the state's counties and towns since [#1349](https://github.com/getcommunityone/open-navigator/issues/1349) (next section); the box transition the Data Center Story has (#1195) is not drawn for topics.

On the home hero, **Start the story** and the next-story button stick to the bottom of the screen until their own place scrolls into view, so they are always reachable ([#1174](https://github.com/getcommunityone/open-navigator/issues/1174)). The desktop hover card ends with "Click to open the story for [state] →". Topic story cards (`GET /api/topics/{id}/states` `newest[]`) carry `speaker_display_name` and `speaker_role` from the same self-introductions (#1231), so a topic card can say who was speaking too. The map's cards prefer a named speaker's own words ("Rob D.", never a full surname): the home map asks `GET /api/data-centers/positions?per_state=3` for up to three quotes per state and side, and named speakers rank first.

### The topic county map (#1349)

Owner, 27 Nov 2026, on `/stories/water-fluoridation?state=AL`: "why do the locations of these meetings not show up on the map". Until then a topic story at a state drew the state's blank outline, because only data centers served meeting counts per government.

- **Where a meeting goes.** Each topic meeting is a recording (`topic_transcript_link.video_id`). Its government is the one the recording is filed under (`event_youtube_with_jurisdiction.jurisdiction_id`, one per video), and the `jurisdictions` mart gives that government's type, geoid and coordinates. A county government is drawn by its geoid. A city, town or school district is drawn as a ring at its coordinates, and its county is found on the map by point-in-polygon on the county shapes the map already loads, because `jurisdictions` has no city-to-county link (`county_name` is empty on cities).
- **The mart.** `topic_place_meeting` (gold, served in `public`): one row per (topic, government), PK `topic_place_meeting_id` = md5(topic_id|jurisdiction_id), FKs to `civicsearch_topic` and `jurisdictions`. It holds the per-government AI reading (`topic_meeting_lean`, the same counts and thresholds as `/state-map`) overlaid onto `/places`, and serves as the fallback source for topics not yet present in `topic_meeting_year`. A meeting counts only when its government is in `jurisdictions`, is in the same state as the topic link (a recording filed under another state's government is left out, so a town is never drawn on the wrong state), and is a county with a geoid or has coordinates. A dbt test, `assert_topics_with_links_have_place_rows` ([#1776](https://github.com/getcommunityone/open-navigator/issues/1776)), fails when a topic has links in `topic_transcript_link` but no row here, so a topic's county map can't fall back to the state outline unnoticed.
- **The endpoint.** `GET /api/topics/{topic_id}/places?state=AL` returns `total_meetings` (the state's distinct meetings, the same as `/states`), `unplaced_meetings` (total minus the placed sum) and `by_place`, in the shape of the data-center map's `counts.by_place`: `jurisdiction_id`, `jurisdiction_name`, `jurisdiction_type`, `geoid`, `latitude`, `longitude`, `meetings`, and the reading as `speakers_against` / `speakers_for` / `speakers_neutral` (meetings read as the public mostly opposed, mostly supported or split; never counted speakers), `silent_meetings` and `disagreement_meetings`. Both `/api/topics/{id}/states` and `/api/topics/{id}/places` count meetings from `topic_meeting_year` (the same sources and dating as `/api/topics/yoy`, [#1449](https://github.com/getcommunityone/open-navigator/issues/1449)) — joining `jurisdictions` by state and normalized government name for `/places` and overlaying AI readings from `topic_place_meeting` when present — so CivicSearch themes and curated topics alike agree between the home headline and the map. **Changed 15 Dec 2026 ([#2926](https://github.com/getcommunityone/open-navigator/issues/2926)).** A place sum is checked against that year mart, not against distinct videos in `topic_transcript_link`. Data-center meetings are counted from `data_center_meeting_mention`, so a place sum can be higher than the transcript-link count and still be inside the year mart.
- **What the map shows.** `StoryCountyMap`, the Data Center Story's county map, with the topic's name in its title ("Water fluoridation meetings by county · Alabama"). Where some meeting was read, a county's dots are banded by the topic's own position words (for example **End fluoridation** and **Keep fluoride in the water**); otherwise counties are grey by meetings (**Came up at meetings, no side known**). Hovering a county quotes one of its passages from What was said. Clicking a county or a ring opens the story at that town; topic stories are still counted by state, so the page keeps all of the state, highlights the town's county, and says the town on its own isn't available yet.
- **Meetings that can't be placed** are never spread or guessed: the line under the map says how many ("2 meetings couldn't be placed on the map and are not shaded."). When none can be placed, the outline above is drawn instead.
- **How many are placed** (local warehouse, 27 Nov 2026): water fluoridation 524 of 526 meetings (99.6%), short-term rentals 4,178 of 4,186 (99.8%), license plate readers 1,230 of 1,235 (99.6%), pickleball 3,988 of 4,014 (99.4%), guns 7,616 of 7,684 (99.1%). Alabama water fluoridation: all 22 meetings, across 10 governments. The unplaced remainder is almost all recordings filed under a government in another state than the topic link's.
- **The home card** at a state uses the same map, and a click opens the topic story at that town.
- **The Overview's left column** says where the topic came up once, in its headline. A subhead or lede that only restates it ("Where … came up at local meetings in …", or the generic "What local governments said about …, in the words said at the meeting.") is dropped (`web_app/src/utils/overviewLead.ts`); a lede with its own copy (guns, pickleball, short-term rentals) stays.

## Browse all topics: every major meeting topic, last year against this year (#1343, #1361)

`/browse-topics/all?state=&city=&show=&sort=` compares every major meeting topic in `civicsearch_topic` (both curated story topics and CivicSearch meeting topics, 95 topics total) in one animated dumbbell ([#1343](https://github.com/getcommunityone/open-navigator/issues/1343), [#1361](https://github.com/getcommunityone/open-navigator/issues/1361)). Each row is a topic: the hollow dot is the last full year, the filled dot is this year to date, labelled by its months (for example **Jan–Nov 2026**, through the latest dated topic meeting in the place), and the line between them is the change. Rows default to sorting by change, largest rise first (`Biggest rise`), or can be sorted by `Most discussed` (`?sort=latest`) or `Most heated` (`?sort=heat`, [#1407](https://github.com/getcommunityone/open-navigator/issues/1407)): the mean heat (1-5) a classifier rated from public speakers' own words on the topic in the place, all years (`meeting_speaker_topic_side`, see [Speaker stance classifier](../development/speaker-stance-classifier.md)); a topic needs at least 20 rated speakers, otherwise its row says **too few rated**, and each rated row ends with a flame and its mean (**🔥 3.7**) in place of the change. Each value sits over its dot and the relative change is written at the end of the row with its sign (**+456%**, **−20%**). The note under the title says the change is relative (+100% means it doubled). On desktop a topic name longer than the label column wraps to two lines inside it, with an ellipsis after that, so it never runs into the dots; in **Meeting count** mode an axis tick between whole numbers prints its value (**12.5**), never a rounded one ([#1596](https://github.com/getcommunityone/open-navigator/issues/1596)). Rising rows are teal and falling rows ochre (the house theme's two data colours, a blue–yellow pair that stays distinct under red–green colour blindness), and the sign carries the direction without colour. The dots grow in and the line draws when the chart scrolls into view; under prefers-reduced-motion it is drawn in its final state. A topic filter (`?show=all|candidates|stories`) switches between **All major topics**, **Not yet a story** (rising or high-volume meeting topics without a story yet), and **Live stories**. Tapping a live story opens `/stories/<slug>?state=&city=`; tapping a topic without a story yet opens `/browse-topics?topic_id=<id>&state=&city=`. On a phone the rows use the compact dumbbell from [#1268](https://github.com/getcommunityone/open-navigator/issues/1268) (label and change on one line, values over the dots, no axis) and fit 360px with no sideways scroll.

**What the dots measure.** By default, the share of recorded meetings that discussed the topic: distinct topic meetings divided by all recorded (transcribed) meetings in the place that year (`recorded_meeting_year`). Recordings grew from 14,038 meetings in 2025 to 16,873 in 2026 nationally, so raw counts would show almost every topic rising; the share corrects for that. A toggle shows raw meeting counts instead, with a note that this year is not a full year.

**When a topic isn't compared.** A topic needs at least 5 meetings in each year (the shared minimum, `MIN_SCOPE_MEETINGS`), and the place at least 20 recorded meetings in each year (the period dumbbell's `MIN_RECORDED_MEETINGS`). Otherwise the topic is listed under **Too few meetings to compare** with its two counts, and topics with no tagged meetings in either year share one line; none of them is given a change. When one year recorded under a quarter of the other's meetings in the place, the note says so and asks the reader to read that year with care (the timeline's thin-year ratio, #1207).

**The place.** The eyebrow and the 📍 chip name the scope the numbers use (National, the state, or the city), with one-click links to broaden (city → **All of GA** → **National**), preserving the active `?show=` and `?sort=` controls. Browse Topics (**Compare all topics, last year against this year →**) links here with the place carried. It is its own route rather than the top of Browse Topics because that page opens on decision cards, and the chart wants the full width and a deep link.

**Data.** `public.topic_meeting_year` (dbt mart, `gold` → `public`, primary key `topic_meeting_year_id`, foreign key `topic_id` → `civicsearch_topic`) aggregates distinct recorded meetings per `(topic_id, state_code, jurisdiction_name, meeting_year)` across `data_center_meeting_mention` (for `data-centers`) and `int_transcript_keyword_topic` + `event_documents` (for every other topic — matching `topic_transcript_link` for curated topics and `>= 2` multi-word phrase hits for CivicSearch topics). `GET /api/topics/yoy?state=&city=&source=` (`api/routes/topic_yoy.py`) joins `public.civicsearch_topic`, `public.topic_meeting_year`, and `public.recorded_meeting_year`, returning `topic_id`, `slug`, `name`, `source` (`'curated'` or `'civicsearch'`), `has_story`, `year_a`, `year_b` (strings), `meetings_a`, `meetings_b`, `recorded_a`, `recorded_b`, `share_a`, `share_b` and `comparable`; the response adds `year_b_through`, `year_b_partial`, `thin_year`, `min_meetings` and `min_recorded_meetings`. `tests/test_api_topic_yoy.py` checks each topic id against its own rows in `topic_meeting_year`, and the recorded totals against `recorded_meeting_year` ([#2926](https://github.com/getcommunityone/open-navigator/issues/2926)). A curated topic and a CivicSearch theme can share a slug, so the check is not a sum across those ids.

**Guns yearly totals (#1752).** `/api/topics/yoy` serves the curated Guns topic (`topic_id` 100005) from `topic_meeting_year`. That mart counts one meeting per `meeting_source_map` key, dated by that map, with student events left out (#3218, #2030). It reads `int_transcript_keyword_topic`, not `topic_transcript_link`. `topic_transcript_link` counts distinct video copies by the link's `event_date`, so a raw link count sits above the served year total. On the local warehouse on 2026-12-20, Guns `topic_meeting_year` was 3,191 (2025) and 3,965 (2026); `topic_transcript_link` by `event_date` was 3,341 and 4,087. Dating those links by `meeting_source_map` and counting distinct meeting keys gives 3,191 and 3,967. The live check compares the API with `topic_meeting_year`, which is the table the page serves.

## Topic stories, screen by screen (#1224)

Owner, 26 Nov 2026: "All the stories should have horizontal scroll drill down with swipe like data center." Every topic
story (`/stories/guns`, `/stories/pickleball`, `/stories/water-fluoridation` and the rest) is now told one screen at a
time on the Data Center Story's screen machine (`components/stance/useStoryScreens.ts`), each screen drawn with the same
frame (`components/stance/StoryScreenFrame.tsx`), with `?screen=` deep links and the keys.

**A link to a screen opens that screen ([#1702](https://github.com/getcommunityone/open-navigator/issues/1702)).** `/stories/<story>?screen=<id>` lands on the screen it names and keeps its address, on a phone as on a desktop. Two rules in `useStoryScreens.ts` hold this. The landing is an instant jump, never the page's default smooth scroll: screens with no data drop out while the page loads, so an animated landing was aimed at a position that had moved, and could come to rest on another screen or, for the last screen, at the end of the document. And between one landing being torn down and the next being set up, nothing the scroller reports is written to the address; before, the screen that happened to be passing was written to `?screen=`, so the page ended on the right screen while its address named another. `web_app/e2e/story-deep-link.check.mjs` loads a set of `?screen=` links on two phone profiles and a desktop and fails if the address changes, if another screen is written while loading, if the screen asked for is not the one showing, or if a link's screen no longer exists. It is run by hand (`node e2e/story-deep-link.check.mjs --base <app address>`); no CI job runs the e2e checks.

**Next lands on the next screen ([#1351](https://github.com/getcommunityone/open-navigator/issues/1351)).** The top bar's height follows the headline of the screen arriving, and every phone screen is the window minus that bar, so the screens move while the page scrolls to one. A jump aimed once came to rest short of the screen (about 280px on a tall phone window) and the scroller read the next screen, so Next, a key or a progress segment skipped one. `useStoryScreens.ts` now keeps the page aimed at the screen asked for for a second and a half (`reaim`), until the reader takes over. Walk Next with `web_app/e2e/story-header.check.mjs`.

**Overview is the first screen** ([#1282](https://github.com/getcommunityone/open-navigator/issues/1282), owner, 27 Nov 2026): a story has no separate cover. It opens on Overview, with Back hidden. The points the cover used to carry (the Data Center Story's numbered points, its subhead and basis; a topic story's subhead, lede and notes) sit in Overview's left column under its headline, and the map is on the right. The big faded screen word is gone, so nothing sits behind the map or the Next button. `?screen=overview` and a plain link open the same first screen.

**Layout** (owner, 27 Nov 2026: "a right Next green button at bottom right always visible. The two buttons is
confusing."):

- **Close (×)** at the top right of the story's bar, the same box on every screen; it goes home keeping the scope
  (`/?state=CA`), and **Escape** does the same (`components/stance/StoryClose.tsx`). While a headline's ⓘ explanation is open, Escape closes only that panel and the story stays (the open panel carries `data-keeps-escape-open`, [#3071](https://github.com/getcommunityone/open-navigator/issues/3071)). There is no "← Data stories" crumb
  and no "Showing: … · National only" row: the place changes only through the title's place blank.
- **One green Next →** fixed at the bottom right of every screen (`components/stance/StoryNextButton.tsx`). On a screen it
  goes to the next one; on the last screen it becomes a quiet **Done** that closes the
  story. There is no Start / Next story pair and no "Next story" button anywhere: readers pick the next story
  on home.
- **Back**: inline at the bottom of each screen's left column on a wide screen; at the left of the phone's bottom bar,
  beside the progress dots, from the second screen on.
- **Progress**: the segments in the top bar on a wide screen (each a button, "3 of 6: Who spoke"), the dots in the phone
  bar.
- `web_app/e2e/story-next.check.mjs` steps every screen at Pixel 7, iPhone 13 and 1440×900 (Next, a segment, a swipe) and
  checks Next and Close stay at the same spots.

| Screen (`?screen=`) | Shows | Left out when |
| --- | --- | --- |
| Overview (`overview`) | The caption (#1125) and the national state box map in the topic's AI-reading colours and position words (#1200); a state's boxes open the story for that state. | Never. |
| Over time (`timeline`) | The trend line with its milestone track and the period dumbbell (#1140). | No meetings on record in scope. |
| Who spoke (`positions`) | The public's position in the meetings the AI read, one bar per position in the topic's words (against, for, both sides spoke, didn't speak on it), with the headline's conclusion (majority, split, or too few). Meetings, never counted speakers. | No AI reading served for the scope. |
| Companies (`companies`) | The platforms named in the record (topics with a companies list, today short-term rentals). | No company named in scope; topics without a list never have it. |
| What was said (`said`) | Meeting passages quoted from the transcript with the matched words marked, each with who spoke and the meeting's position (see "People and position on What was said" below); meetings where the public took a position first, then a vote or a named speaker, then **Mentioned in passing**; **Show more meetings**. | No meetings in scope. |
| Decisions (`decided`) | Decisions whose record mentions the topic, split into **Decisions on [topic]** and **Mentioned in passing** (see "Decisions: on the topic or in passing" below), each linking its meeting and its page, with **See all**. | None in scope. |
| Recap (`recap`) | The scope's counts and small text links on (every decision, Browse topics, all stories); Next becomes **Done**. | Never. |

A screen left out is not a step, a segment or a Next target. That includes Coming up, Nonprofits and What happened when
nothing is on record, and any screen whose only populated category is the clear outcome (all green). The Overview does
not list them. They are on the story quality report, `/admin/story-quality` (`?story=`, `?state=`, `?city=`; admins only),
one row per screen that was left out and why. When nothing was left out, the report says so and does not draw a row per
screen. While a screen's data loads it stays and says so; a failed request says it could not be loaded. The single
"unit matrix by who spoke" is not drawn for topics: the topic endpoints serve the AI reading as counts per scope, not
one record per meeting.

**Title controls** (owner, 27 Nov 2026): the place word in the title is the place control, and the topic is a control
that lists every live story (the Data Center Story and each topic story, never a coming-soon topic), the same list on
every story; choosing one opens it on its Overview with the place kept. With a state selected, the title names that state
from 5 meetings where its public spoke ("Alabama mostly opposes data centers."); see
[Story captions](../development/story-captions.md).

**Scope.** Topic stories are at state grain (`?state=`; city grain is #1186). Picking a city in the place dialog applies
its state, and the Overview says the city on its own isn't available yet, so the label never names a scope the data doesn't
have. At a state the title leads with the place.

**Titles and headlines** (owner, 2026-11-26): the header title is the short conclusion from the shared caption picker
(`pickCaption`, #1234), with no counts and no "AI reading" text; with nothing on record it reads "California has no
meetings on record about pickleball." Each screen's headline is a plain statement with no counts ("In California, the
public mostly wanted the pickleball courts.", "What was decided on pickleball in California."); the numbers sit in the line
under it. The Overview's headline says what the map shows and never repeats the header title.

**Swipe.** On a touch screen a quick, mostly sideways flick moves the story (left for the next screen, right for the
previous), through the same function as Next and the arrow keys
(`hooks/useSwipeNav.ts`). Vertical scrolling and scroll snap are untouched, and a flick that starts on a control, a dialog
or anything that scrolls sideways itself is left to it.

Design note: [Topic stories, screen by screen](../development/topic-story-screens.md).

### People and position on What was said (#1293)

Owner, 27 Nov 2026: "We need people and position." The Georgia water-fluoridation screen listed nine meetings newest first,
and its first card quoted staff converting a fluoride feed system with no person and no position. Each card now shows:

- **The meeting as the link.** Its name and date open the recording (or the meeting page when there is no recording), and
  on a phone the whole card is the tap target. **Watch the meeting ↗** and **Meeting page** stay as separate links. Topic
  passages carry no timestamp, so the recording opens at the start.
- **Who spoke, only from the record.** "Said by Amy N. · Resident" when the quoted passage's speaker introduced themselves
  (`meeting_passage_speaker`, #1231 / #1245); otherwise **Speaker not identified**. A second line names up to three people
  whose own words in that meeting matched the topic ("Also spoke on it: Tracy B., Lee K. and 2 more", from
  `meeting_comment.topic_ids`). Residents are "First L." at most (the API cuts any fuller name again); possible minors,
  staff and applicants, and everyone at a school-board meeting (a `school_district` jurisdiction, or a jurisdiction or title
  naming a school board, the same rule as `meeting_speaker_intro`) are never named. Officials matched to our officials
  data keep their name and title.
- **Position chips, labelled by source.** No per-speaker stance is published yet, so a chip is never the speaker's. The
  most specific real source is the meeting's AI reading (the count the map and the headline use, #5615): **Public at this
  meeting: …** in the topic's own words (for water fluoridation its five positions, such as "Oppose, each community
  decides", only when they agree with the lean's side), then **Council or board: …** from what the body did (the Votes screen's
  source: "Voted to keep or start fluoridation"). A meeting with neither gets no chip. Both are described in
  [One reading for who spoke and what was decided](../development/trend-measures.md#what-may-still-use-a-count).
- **Order and the summary.** With `sort=people` the list puts meetings where the public took a position first, then a vote
  or a named person, then the ones not read yet, then the ones we read that only mention the topic, under **Mentioned in
  passing**, newest first within each, and a named person first inside a group. The line above the cards comes from the scope's real counts (`position_counts`): "Of 9 meetings: the
  public took no position at any of them. A council or board acted at 4 (4 voted to keep or start fluoridation). 5 only
  mentioned it in passing."

API: `GET /api/topics/{topic_id}/meetings?sort=newest|people` adds, per item, `speaker_display_name`, `speaker_role`,
`commenters`, `commenter_count`, `public_stance`, `public_position`, `vote`, `position`, `position_source`
(`speaker` | `meeting` | `vote`, or null), `in_passing` and `meeting_url`, and on the first page `position_counts`. All are
optional and the default order is unchanged; a serving copy without the lean, speaker or comment tables gets the plain list.

On the local warehouse (27 Nov 2026), across the 17,645 meetings of the 19 topic stories (data centers has its own story):
4,277 cards (24%) name a person (705 the quoted speaker, 4,057 at least one commenter on the topic), 1,825 (10%) carry the
meeting's public position and 2,807 (16%) a council or board action (2,169 of them as the only chip), so 3,994 (23%) have a
chip; none comes from a per-speaker stance. 10,838 (61%) are mentioned in passing. Georgia water fluoridation: 9 meetings, the public took no position at any (all read as "didn't speak on
it"), 4 have a council action (voted to keep or start fluoridation), none names a speaker, 5 are mentioned in passing.

The Data Center Story's Meetings screen does the same in its recording popup: the speaker as served and the
**Public: …** line from `data_center_meeting_lean` (only the readings the maps serve).

### Decisions: on the topic or in passing (#1293)

Owner, 27 Nov 2026, on `/stories/guns?state=AL`: "This looks suspicious on all of these. We need drill-downs to the
meetings." The list showed "Capital Improvement Plan Funds Reallocated from Firearms Training Project" (a budget move) and
"Firearms Sale Permit Granted to Dunham's Athleisure Corporation" as decisions on gun control. A keyword hit is not a
decision on the topic, so `GET /api/topics/{topic_id}/decisions?state=&city=&limit=` splits the decisions whose headline
or statement matched the topic's keywords, with deterministic rules and no model call (`api/routes/topic_relevance.py`):

0. **A headline that settles it** (#5615): "Pickleball Membership Structure Approved" is about pickleball, whatever its
   statement says about fees.
1. **Off-topic wording first**: a budget move, a purchase, training, an award, a crime report, ShotSpotter, a tool called a
   gun. Always **Mentioned in passing**.
2. **Wording that names the policy** the topic's question asks about (`llm.typesafe.topic_lean.TOPICS`, its subject,
   excludes and outcomes; `utils/topicPositions.ts`): "prohibiting felons from possessing firearms", an assault-weapons
   resolution, a shooting-range rezoning, "fluoridation", "short-term rental". **Decisions on [topic]**.
3. **Wording that can be either** (a gun store's sale permit, a licence, a special use): on the topic only when the
   meeting's reading says the public took a side there. The body approving a store's permit is not enough.
4. **Anything else**, and every decision of a topic without rules: on the topic only when the meeting's reading says the
   body acted on the topic. If it can't be classified, it is in passing.

Each panel takes its form from the shared display rule (`pickDisplay`, [#1289](https://github.com/getcommunityone/open-navigator/issues/1289)): the cards for a handful, otherwise a count sentence with the newest cards under a fold, so the matched passage is never dropped. The screen's line gives the real totals ("3 decisions on gun control; 6 more mention guns in passing."). Each card's title
opens the decision page (`/decisions/:id`) and its meeting name and date open the recording (decisions carry no timestamp)
or the meeting page; **Meeting page** and **Decision details** are separate links and the whole card is the tap target.
Alabama guns on the local warehouse: 9 decisions, 3 on gun control (the Tuscaloosa legislative proposals on firearm
possession), 6 in passing (the Shelby County reallocation and the Wetumpka sale permit among them).

The Data Center Story's Decisions screen uses the same rules on `data_center_decision` headlines: its squares group into
**On a data center** and **Mentioned in passing** (`counts.on_topic`, `counts.in_passing` on
`GET /api/data-centers/decisions`), a square opens the decision page, else the meeting page, else the recording, and the
screen's line says how many are on a data center.

### Who supported and opposed each decision (#1320)

Owner, 27 Nov 2026, on the Guns Decisions screen: "still can't see who is saying this." Each decision card now lists the
people the decision record names, then the recorded vote:

- **Supported by: John Faile (City Councilor), Joseph Eatmon, Sr. (City Councilor), … +5** from
  `event_decision.competing_views.dominant_view.held_by`; **Opposed by: …** from `counter_views[].held_by`. When the record
  names supporters and lists no counter view, the card says **No opposition recorded**; a counter view with no names says
  **Opposition recorded; no names on record**. Others the record says spoke on the item (`decision_speakers`) follow as
  **Also spoke: …**. **Vote: 7–0** comes from `vote_tally` when it has a yes count.
- The names come from speaker slugs such as `john_faile_councilor_tuscaloosa` (`api/routes/decision_people.py`).
  Officials are public: a slug with an official title (councilor, mayor, commissioner, chair, chief, clerk, ...) or a name
  matching exactly one current official of the decision's own government (`person_government`, "[place] Government", same
  state) is shown by full name, with the official record's title, else the slug's title. A title heard only as a form of
  address stays in the name with no role ("Chief Sky"). Everyone else is "First L." with no role, and only when a first and
  last name are on record. Students and minors are never shown, residents are never shown for a school-board decision, and
  a slug whose name can't be told from a description or a place is left out.
- `GET /api/topics/{topic_id}/decisions` and `GET /api/data-centers/decisions` return `supported_by[]`, `opposed_by[]`,
  `spoke_on_it[]` (each `{name, role, kind: official | resident}`), `supported_view`, `opposition_recorded` and
  `vote_yes` / `vote_no`. On the Data Center Story the lines sit under each decision in the list.

Local warehouse, 27 Nov 2026: of 599 decisions behind the 19 topic stories, 306 (51%) name at least one person (248 a
supporter, 64 an opponent, 59 another speaker; 248 name at least one official), 157 say no opposition was recorded
and 231 (39%) show a vote. Of 49 data-center decisions, 16 name someone; Alabama's 10 name no one, because their records
carry no `held_by`.

## The heading is a sentence

The story is headed by the longer "What did local meetings in [place] say about [topic]?". The two blanks are the controls: the place blank opens a dialog with one search box for a city, county or ZIP code (pick a suggestion and it applies and closes), one-click **The United States** and **All of [state]**, **Use my location**, and an "Or pick a state" list. It has a close button, and Escape or a click outside closes it too; on a phone it is a bottom sheet. A county has no city grain here, so picking one applies its state and the dialog says "Stories are told by city or state; showing all of [state]". The lookup uses the same geocoder helpers as the home page location search (`web_app/src/utils/resolvePlace.ts`), picks carry the geocoder's own city name so nothing has to be typed exactly, and the choice is kept only in the address (`state` and `city`), never in the saved site-wide location, the topic blank lists the topics that have a story (today only data centers). They are underlined inline controls you can reach with the keyboard, named "Place" and "Topic", and at least 44 pixels tall on a phone. Because the story is built from meeting records, the screens that are things said in meetings (concerns, job claims, passages, agendas, decisions, company-hosted meetings) carry the sentence; sites and projects are marked "For context". The component is `web_app/src/components/stance/SentenceHeading.tsx`; it has the same props as the shared story component being built elsewhere, and the two should be merged.

## The hub

`/stories` is the index of every data story (#1203). Every link labelled **All data stories** opens it: the Browse topics "all" arrow on the home page, and the **All data stories** link at the end of the last story (`nextStoryLink` in `web_app/src/utils/storyNav.ts`). The page is `web_app/src/pages/DataStories.tsx`; the card list is `storyIndexCards` in `web_app/src/utils/storyIndex.ts`, with tests.

- **Header and place.** The heading names the place every card is read for: "All data stories · National", "All data stories · Alabama", "All data stories · Tuscaloosa, Alabama". The place is the URL's `?state=&city=`. The place button (`PlaceControl`) names the reader's saved town when the page shows somewhere else ("Kingsport, TN") and switches to it in one click, without asking again; on that town it reads **Change town**, and with none saved **Choose your town**, both of which open the place picker (#4562). **All of [state]** / **National** broaden in one click. Every Start link carries the place.
- **One card per story, in the home order.** Data centers first, then the topics in the home chip bar's order (`buildTiles` in `web_app/src/utils/homeTopicTiles.ts` / `useTopicStories().live`), then any other live curated topic, most meetings first. Guides (starting a nonprofit, insurance) are not meeting stories and are not listed.
- **A live card** names the topic, then its title from the shared caption picker (`pickCaption`), the same title the home card and the story show for the place, then the meetings on record for the place from the caption facts ("71 meetings on record in Alabama"), then **Start the [topic] story →**. A count that is not on record is not shown (never a zero); while the facts load the title's place is held so the question does not flash first.
- **Only stories that open.** A topic with no meetings yet has no card; it gets one by itself once it has meetings ([#5375](https://github.com/getcommunityone/open-navigator/issues/5375)). Until the topic catalog answers, only data centers is listed; if it fails, the page says so.
- **The data center record.** The former data-center hub's counts row and **Who spoke for and against** are kept as the Data centers card's detail, **What the data center records cover**, loaded only when opened. The rules for those figures are below. Every count is the endpoint's own whole-scope total, a count that is missing or zero is left out, and under a city a count the source cannot narrow to a city (sites) is labelled with its own, wider place.

### Public comments

**Public and officials, and where they disagree (#1330).** The screen opens with who took which side: "Public: 6 against · 2
both sides spoke (8 meetings)" and "Officials: … (N meetings); decisions: N went for, M against …; named supporters N · opposers M". Where officials sided
against the public it headlines that ("In Georgia, officials sided against the public in 11 of 27 meetings where both took a
side."), and the count opens those meetings with their recordings. The hand-counted figures below are labelled "Speakers
counted by hand". Details: [Story captions](../development/story-captions.md) (#1330).

When the positions table is loaded, the Data centers card's detail on `/stories` shows what people said about data centers at local meetings in the place in scope, as five figures and one chart (under the power/water/land hook). The story's own **Public comments** screen always has this block:

| Figure | What it counts |
| --- | --- |
| spoke for | Public speakers who asked the body to approve a data center item |
| spoke against | Public speakers who asked the body not to |
| asked a question | Public speakers who only asked questions |
| votes for | Yes votes on data center decisions that recorded a tally |
| votes against | No votes on those decisions |

The chart has one mark per speaker, grouped and headed by what they did ("Spoke against · 23 speakers · 56%"). Each group has its own colour and its own shape, so colour is never the only cue: teal squares for, red diamonds against, open light-plum squares for a question, and short plum bars for speakers who took no side. When there are more than 240 speakers one mark stands for several, and the line under the chart says how many ("Each dot is 10 speakers; the last dot of a group is what is left over."). One line under it says what is counted and where: "Speakers at local meetings in Alabama where a data center item was discussed. From 6 meetings and 3 decisions with a recorded vote."

Only comments about the data center item count. A comment on another item of the same meeting never does. The rule, and what it misses, is in [Who spoke up about data centers](../development/data-center-who-spoke-up.md).

A figure with no data behind it is never shown as zero:

- When no decision in scope recorded a tally, both vote figures read **not recorded**, with "Votes were not recorded for these decisions."
- When no public comment on a data center item is on record for the place, the three speaker figures read **not recorded**, with "No public comment on a data center item is on record for these meetings."
- A real zero beside real counts stays zero (nobody spoke for, eleven spoke against).
- Until the table behind these figures has been built in the database, the Public comments screen is left out of the story and listed on the story quality report; the `/stories` detail omits the block entirely so the care-first hook and Start stay in view (#962, #1509).

The figures come from `GET /api/data-centers/positions?state=&city=&limit=`, which sums the dbt mart `data_center_meeting_position` for the place and returns a few of the speakers' own words on each side from `data_center_public_comment`. The block is `web_app/src/components/stance/PositionsBlock.tsx`; its figures, caption and "not recorded" rules are `positionFigures` and `positionsCaption` in `web_app/src/utils/dataStory.ts`, with tests.

**The speaker card ([#1675](https://github.com/getcommunityone/open-navigator/issues/1675)).** Every quoted speaker is drawn by one component, `QuoteCard`, on the Public comments quote lists, the home map's hover card and the video player's quote. From top to bottom it shows the quote verbatim, a role chip and a position chip, the name, place and date, and then the watch button where the surface has one. The role chip reads Resident, Official (with the office when the record gives one, such as "Official · Mayor"), Staff, Applicant or developer, Advocacy group, or the served words for any other role (Expert, Business owner, Other). A missing role or "Not stated" reads "Role not on record". Residents and officials differ by icon and by fill as well as by words, and no role chip uses a stance colour. The position chip is on the stance colour and says Spoke for, Spoke against, Asked a question or Took no side. The screen has two labelled groups. **The public** lists the quotes. **Officials** keeps the served counts of meetings and says that officials' own statements are not on record for this story, because the API serves none; a zero count is left out. A name is printed exactly as served and a missing name is left out. When a meeting has related state bills, the card lists each bill with what it does to the topic (Restricts, Incentivizes, or Protects) and its status when known, without comparing it to the story's title ([#1786](https://github.com/getcommunityone/open-navigator/issues/1786)). Every served quote still shows under its served stance: the rule that a quote appears only when its words support the stance waits on the owner ([the design page](../development/site-usability-refactor-design.md)).

**The watch control ([#1676](https://github.com/getcommunityone/open-navigator/issues/1676)).** Under each quote is one button with a play icon (`SideColumn`, `web_app/src/components/stance/SidesBlock.tsx`). It plays the recording in the page, in the same player the charts use (`MeetingVideoModal`), with the speaker card (quote, role chip, position chip, name, place and date) beside it and a link out to YouTube. The button reads **Watch this moment** only when the quote's start time is on record (`start_seconds`); then the player opens at that second. Without a start time it reads **Watch the meeting** and the player opens at the beginning. A recording that isn't on YouTube keeps a plain link with the same wording. Closing the player returns focus to the button. On touch screens the button is at least 44px tall.

The list behind "officials sided against the public" has no moment on record (a meeting's reading carries no time), so its heading says each link opens the whole meeting. In a collapsed record list such as "Show the 500 meeting passages" (`RecordList`, `FitDisplay.tsx`), each passage shows its own words under the title, with the matched term marked, and the speaker and role when the record names them.

### Tap a number to see the records behind it (#1288)

Every figure on the **Public comments** screen that has records behind it is a button: tap it (or press Enter on it) and the list of those records opens. On a wide screen the list opens inline under the figures; on a phone it is a bottom sheet over the screen, with a **Close** button, a tap on the dimmed page or Escape to close it. The list is for the place in the URL (`?state=&city=`), the same scope as the figure, and its header says that scope. It loads 25 rows at a time ("Show more (25 of 60)") and ends with "All 60 shown."

| Number | The list | Endpoint |
| --- | --- | --- |
| spoke for / spoke against / asked a question | Each counted speaker: their words verbatim, with the data center words marked; "First L." when the name was heard; the place and date; **Watch this moment** at the timestamp; and why the comment counts ("Counted because the decision it was on names a data center: …") | `GET /api/data-centers/speakers?side=for\|against\|question&state=&city=&limit=&offset=` |
| votes for / votes against | Each data center decision with a recorded tally and at least one vote on that side: its headline (linking to `/decisions/:id`), the tally, the outcome, the place and date | `GET /api/data-centers/vote-decisions?side=for\|against&state=&city=&limit=&offset=` |
| the public comments line ("60 public comments at 10 local governments…"), **Mention AI**, **Name &lt;company&gt;** | Each public comment segmented from our captions that the count includes: speaker "First L." when known, the place and date, **Watch this comment** at its start, and the keywords it matched | `GET /api/data-centers/comments?year=&state=&city=&ai=&company=&limit=&offset=` |
| Overview: meeting passages quoted (#1292) | Each quoted passage, newest meeting first: its meeting title, the verbatim words with the data center words marked, the place and date, and **Open this passage** at its moment. The list's `total` is `counts.passages`, the number on the tile | `GET /api/data-centers/meeting-mentions?state=&city=&limit=&offset=` |
| Overview: meeting agendas that name a data center (#1292) | Each agenda: its meeting title, the verbatim agenda excerpt with the data center words marked, the place and date ("date not on the agenda" when it has none), and **Open the agenda**. The tile is the list's own `total`, so undated agendas count in both | `GET /api/data-centers/agenda-items?state=&city=&limit=&offset=` |
| Overview: jobs claims made in meetings (#1292) | Each claim: the speaker's words, "First L." unless an official, the phase and headcount, the date, and **Open this moment** | `GET /api/data-centers/job-claims?state=&city=&limit=&offset=` |
| Overview: data center sites on record (#1292) | Each site: its name, status, owner and place, and its source linked. The tile counts every site on record and says when cancelled ones are included; the Sites sentence and the home card leave out cancelled and dropped sites. Sites are listed by state (the source has no city field), so under a city the list and its header are the state's, as the tile's label says | `GET /api/data-centers/sites?state=&limit=&offset=` |
| Overview: data center projects on record (#1292) | Each project: its name, the passage that names it, the place, status and announcement date, and its source | `GET /api/data-centers/projects?state=&city=&limit=&offset=` |
| Overview: meetings (#1292, seventh part) | Each meeting the topic's map counts, newest first: its title (or its place when the record has no title), the place and date, and **Open the meeting**. Only when the caption facts say `meetings_listed: true`: the tile is then `sum(topic_meeting_year.meetings)` for the nation or a state, and `topic_meeting_year` aggregates `topic_meeting`, so the list's `total` is the tile. Under a city, for data centers without v4 readings (the mention count), or when the count fell back to the transcript links or the browse marts, it is false and the tile stays plain | `GET /api/topics/{topic}/counted-meetings?state=&limit=&offset=` |
| Topic story, **Who spoke**: each position bar (#1292) | Each meeting the AI read with that reading, newest first: its title (or its place when the record has no title), the place and date, and **Open the meeting**. The reading is of the whole meeting, so the link opens the meeting, not a moment, and the header says so. The list is read with the same side (Compare) and question as the bars, so its `total` is the bar's number | `GET /api/topics/{topic}/meetings-by-reading?reading=against\|for\|split\|silent&state=&city=&side=&proposition=&limit=&offset=` |

**Changed 29 Dec 2026 ([#5585](https://github.com/getcommunityone/open-navigator/issues/5585)):** these two lists of meetings take their titles from `topic_transcript_link` (`meeting_title_sql`), and a private person's name in a title is shortened. They had asked `topic_meeting_lean` for a title column it no longer has, so the Overview's list didn't open. `tests/test_topic_meeting_lists_read_real_columns_5585.py` checks every column both lists name against the dbt schema files.

**Changed 29 Dec 2026 ([#5597](https://github.com/getcommunityone/open-navigator/issues/5597)):** the Local issues map lists the same meetings, from the same `counted-meetings`. For an open county it adds `jurisdiction_ids`, the governments the map's county figure is added up from (at most 300, and only with `state`), so the list's `total` is that figure. A name is matched to a government by the same SQL as `/api/topics/{id}/places`. A title that is unsafe or names a student's event is left out, and the meeting still counts. Each row also has `excerpt`, the verbatim passage that matched, and `start_seconds`, where it starts in the recording; both are null when we hold none, and unsafe words are never quoted. `date` is the stored day, except when the recording's own title gives a day more than a week earlier: some governments post old recordings today, and the stored day is then the posting day (`api/meeting_title_date.py`; Open Publica's titles are written by a model, so they are not used). The rows are still in the order of the stored day.

The rule: **the list adds up to the number on the tile.** Each endpoint counts with the filter the figure's own endpoint uses (`/positions` scopes on `data_center_meeting_position`; `/comment-metrics` on `data_center_comment` with its `_where`), and pytest checks the filters are the same. A speaker figure counts rows, so the list has that many rows. A vote figure counts votes, not decisions: "8 votes for" opens "8 votes for in 1 decision", and the tallies listed sum to 8.

What doesn't open:

- A figure that is 0, "not recorded" or "—" is plain text: there is nothing to list.
- The caption comments have **no quote**. `meeting_comment` stores no comment text, on purpose (privacy by construction, #1233), so the list links to the moment in the recording instead, and says why. A comment the segmenter flagged as a possible minor is still listed, so the count adds up, but with no name, no link and no keywords.
- The overview's **meetings** count opens for the nation and a state (seventh part of #1292, 16 Dec 2026); under a city it stays plain, because the city's count comes from other sources (`topic_place_meeting`, the data center mentions) that the list doesn't match. The topic story's position bars open their meetings (sixth part of #1292, 16 Dec 2026); a few meetings read are a sentence, not bars, and the sentence's numbers stay plain. The agendas, jobs claims, sites and projects counts open (second part of #1292, 15 Dec 2026), and the **meeting passages** count opens its passages (fourth part, 16 Dec 2026).
  - **16 Dec 2026, seventh part of #1292:** the dbt mart `topic_meeting` (one row per topic and meeting; PK
    `topic_meeting_id` = md5(topic_id|meeting_key), FK `topic_id` → `civicsearch_topic`) holds the meetings
    `topic_meeting_year` counts, and `topic_meeting_year` now aggregates it. The dbt test
    `assert_topic_meeting_adds_up_to_topic_meeting_year` checks every topic, state and year. `GET
    /api/topics/{topic}/counted-meetings` lists it (`api/routes/topic_counted_meetings.py`), and the Overview's
    meetings tile opens it (`meetingsDrillTopic` in `dataStory.ts`, the `meetings` `DrillKind`).
  - **16 Dec 2026, fifth part of #1292:** the topic story's position bars have their list endpoint,
    `GET /api/topics/{topic}/meetings-by-reading?reading=against|for|split|silent&state=&city=&side=&proposition=&limit=&offset=`.
    It reads the scope, side and proposition exactly as `caption-facts` does (the same default proposition), and each
    reading filters on the same SQL fragment as its `public_<reading>_meetings` count, so `total` is the bar's number:
    one row per meeting (place, date, title where the record has one), newest first. A v4 topic reads `v4_stance` on
    the chosen side; any other topic reads `topic_meeting_lean` (`data_center_meeting_lean` for data centers) without
    keyword false hits. pytest checks each fragment against the count's. The bars open it since the sixth part (same day).
  - **16 Dec 2026, third part of #1292:** `GET /api/data-centers/meeting-mentions` now takes `group=meeting`, which gives one row per meeting (its first passage, newest meeting first), and `offset`. It returns `total`: `counts.meetings` when grouped, `counts.passages` otherwise, and null with `quotes_per_state`. So a list of meetings adds up to the meetings count, and a list of passages adds up to the passages count.
  - **16 Dec 2026, fourth part of #1292:** the **meeting passages** count opens its passages (the ungrouped list, whose `total` is `counts.passages`). The meetings drill is still to come: when the topic's readings are known, the meetings tile shows the read meetings (#2077), not `counts.meetings`, so its drill has to open the meetings the readings count.
  - **15 Dec 2026, first part of #1292:** `GET /api/data-centers/sites`, `/agenda-items`, `/job-claims` and `/projects` now take `offset` next to `limit`, and return `total`: the number of rows the list holds for its filters, across every page. Sites count only the `status` asked for, agendas count `when` (with **all**, undated agendas included), and job claims count every phase. `total` is null when the table isn't there. The tiles don't open yet. Still to do: `meeting-mentions` grouped one row per meeting, the topic story's meetings-by-reading list, and the drills themselves.

The buttons and the list are `web_app/src/components/stance/KpiDrill.tsx` (`DrillValue`, `KpiDrillSheet`), used by `PositionsBlock.tsx`, `CommentMetricsBlock.tsx` and the Overview's `StatRow.tsx`; the client is `web_app/src/api/storyDrill.ts`; the routes are `api/routes/data_center_drill.py`.

## The Data Center Story

The screens below, in this order. A screen with nothing on record for the place is left out, and so is one that is all one clear outcome (every site operating, every counted speaker for it, or a chain where what followed was only the public supporting it, a body advancing it, or a bill enacted). "N of M" counts only the screens shown. A table that is not loaded yet is left out the same way, and listed on the story quality report rather than shown as a quiet full screen. Each screen has a short word as its header (never a number), and each progress segment in the top bar is named after its screen ("3 of 11: Sites"). The id is what `?screen=` carries. The story opens on the record, not on the question (#950).

| Screen | Word | Id | What it shows |
| --- | --- | --- | --- |
| Opener | Overview | `overview` | A dot map of the country: each state's dots shaded by its real number of meetings where a data center came up, nationally (none stays grey). Hover or choose a state to read its count; clicking a state narrows the whole story to it (`?state=`). In a state or city scope that state stands out and the rest are muted but keep their own counts; clicking it again broadens (city → state → country), and **United States** goes straight to the country. A data table lists every state with a count. In a state or city scope the map is that state's counties instead, like the Census map's state drill-down, in the home box map's colours: where its governments have speakers on record, a county's dots are split in bands by the real counts of those who spoke against, for, asked a question or took no side; a county with meetings where no side is known is grey, light to dark by its real meeting count; a county with none takes the empty colour, and the legend matches the home map's, with the same words (**Came up at meetings, no side known (darker = more meetings)**, **No meetings found**; the wording is from [#1769](https://github.com/getcommunityone/open-navigator/issues/1769)) ([#1106](https://github.com/getcommunityone/open-navigator/issues/1106)). A county government counts by its geoid; a city, town or school district is placed by its coordinates and drawn as a ring. Hovering a county quotes one of its passages and gives its stance counts, and the data table lists counties with their governments. A government that can't be placed is named under the map, not shaded ([#1039](https://github.com/getcommunityone/open-navigator/issues/1039)). Each ring's government is named beside it in the Data Explorer's label style (dark text, white halo), largest meeting counts first, and a label that would overlap one already drawn is left out; a county government is named at its county's centre only when that spot is free. At a state or city scope the Overview headline says which way speakers leaned once at least as many are on record as the national headline needs (10): two thirds or more against reads "Arizona pushed back: 11 of 12 speakers spoke against data centers.", two thirds or more for reads "… welcomed data centers …", otherwise "… was split …"; the meeting count moves to the line under it, and with fewer speakers the neutral count stays ([#1115](https://github.com/getcommunityone/open-navigator/issues/1115)). On a phone the maps say **Tap** instead of **Hover**, and tapping a county selects it like hovering does ([#1057](https://github.com/getcommunityone/open-navigator/issues/1057)). Then the row of large real counts ([#970](https://github.com/getcommunityone/open-navigator/issues/970)) |
| Public comments | Public comments | `voices` | The five figures, one dot per speaker, and up to three of the speakers' own words on each side, each with a button that plays the recording in the page (at the quote's second when it is on record) |
| Where they are | Sites | `sites` | Data center sites by status, one square per site. A square opens that site's record in the page, not its source ([#1700](https://github.com/getcommunityone/open-navigator/issues/1700)) |
| How they grew | Over time | `over-time` | For context ([#1348](https://github.com/getcommunityone/open-navigator/issues/1348)): a map of every data center site, placed by the year of its start date (or, for a site with no start date, the year a source first listed it, drawn as a square), a year slider that plays from the first year to the last projected one, a stacked strip of the running total by phase per year, and a record for the site tapped. See [Data centers over time](#data-centers-over-time-1348) |
| What is proposed | Projects | `projects` | Projects by status (one dot per project) |
| What is promised | Jobs promised | `jobs` | Jobs claims by phase (one dot per claim) |
| What is raised | Concerns | `concerns` | A dumbbell ([#1209](https://github.com/getcommunityone/open-navigator/issues/1209)): in a state or city, one row per concern, hollow dot = its share of national concern mentions, filled dot = its share of the place's, the difference in percentage points on the right (a fall in the warning colour), sorted **By [place]**, **By difference** or **Nationally**. Nationally there is one dot per concern, its share of all mentions: the records count objections per area, not per concern, so there is no second value to compare. Concerns with fewer than 2 mentions in the place are left out and the note names them. **Show data table** lists every row |
| When it comes up | Said in meetings | `meetings` | Meeting passages by year (one dot per passage). Hovering or focusing a dot previews the recording's thumbnail, title, place and date; clicking it (or Enter / Space) plays the recording in a dialog from the quoted moment. Nothing loads from YouTube before the hover, and the player exists only while the dialog is open: Escape, Close or a click outside removes it and returns focus to the dot ([#972](https://github.com/getcommunityone/open-navigator/issues/972)) |
| What is on the agenda | On the agenda | `agendas` | Agendas for upcoming and past meetings |
| What was decided | Decisions | `decisions` | Decisions on data center items, debated or taken up without debate (one dot per decision, titled with its outcome as recorded); a debated one links to its page, one without debate to the meeting recording. When the table isn't in the database, the screen is left out and listed on the story quality report ([#933](https://github.com/getcommunityone/open-navigator/issues/933), [#1509](https://github.com/getcommunityone/open-navigator/issues/1509)) |
| Where people gather | Company meetings | `gatherings` | Company-hosted meetings by kind |
| What you can do | What you can do | `next-steps` | **Changed 5 Dec 2026 ([#1692](https://github.com/getcommunityone/open-navigator/issues/1692)):** the step before Your answer, in every story and every place; it is never left out for lack of data. It lists, from real records only: the next upcoming meetings and hearings (the Coming up data) when there are any; otherwise how many local governments in the place have meetings in our recordings (`/api/coverage/recorded-meetings`, a count), then the top governments by recorded meetings, each linked to its meetings page, with an "All N governments" link to the jurisdictions search for the place (**Changed 5 Dec 2026 ([#1916](https://github.com/getcommunityone/open-navigator/issues/1916)):** `GET /api/coverage/recorded-meetings` also returns `governments_top`, `[{jurisdiction_id, name, meetings, last_meeting_year}]`, top 10 by meetings from `recorded_meeting_year` (one row per government; `governments` stays the count; there is no `jurisdiction_type`, the mart doesn't carry it; the links go to `/jurisdiction/<jurisdiction_id>/meetings`; on a phone the first three show and the rest wait behind "More on this screen"; null when unavailable); the nonprofits tied to the topic there (the first three); and a **Find your town** button that opens the header's place picker. Where the place has no recorded meetings it says so, and that many governments aren't in our recordings yet. No sample meeting, date or advice is shown. Where the list is null or empty nothing is invented: the count and the search link stay |
| Your answer | Your answer | `verdict` | After the record: the topic question, how readers answered, then the challenge |

### One name per record (#1696)

**Changed 5 Dec 2026 ([#1696](https://github.com/getcommunityone/open-navigator/issues/1696)).** The Data Center Story and `/data-centers` called the same records by different names. Each kind of record now has one name, used as the screen title, in the progress bar and menu, and as the section heading on `/data-centers`. The names live in one module, `web_app/src/utils/recordNames.ts`, which both pages read:

| Record | Was (story) | Now (story and `/data-centers`) | Section anchor |
| --- | --- | --- | --- |
| Hearings and meetings ahead | Coming up | Story: **Coming up** (it also lists open state bills); `/data-centers` and the screen's link: Hearings coming up | `#hearings-heading` |
| Jobs claims | Promises | Jobs promised | `#jobs-promised-heading` |
| Passages from meetings | Meetings | Said in meetings | `#mentions-heading` |
| Agendas | Agendas | On the agenda | `#agenda-heading` |
| Sites | Sites | Sites | `#sites-heading` |
| Projects | Proposals | Projects | `#projects-heading` |
| Company-hosted meetings | Gatherings | Company meetings | `#community-events-heading` |

Each of those screens has a link under its text, "`<name>`: every record", to `/data-centers?state=<code>&city=<name>#<anchor>`; the place is kept, and a national story has no query. `/data-centers` reads `?state=&city=` for its label and data, and when the address ends in an anchor it scrolls there once that section has rendered. Sites are placed by state only, so that section's label says the state. Screens with no section there (Overview, Nonprofits, What happened, Public comments, Concerns, Decisions, Over time, Your answer) have no link.

### Data centers over time (#1348)

The **Over time** screen (`?screen=over-time`) answers "how many data centers are there here, and since when?" from
`GET /api/data-centers/sites-timeline?state=`, backed by the dbt mart `data_center_site_timeline` (one row per site, PK and
FK `data_center_site_id`).

- **Every site, by its date basis ([#1428](https://github.com/getcommunityone/open-navigator/issues/1428)).** The map draws
  every site with coordinates, and today's frame holds every site at its current status. `appear_basis` says how each
  site's year is known, checked in this order:
  - `announced`: the US Data Center Registry's announced date. It publishes day, month or year-only dates, and staging
    keeps the year of all three.
  - `epoch_first_report`: Epoch AI's first dated timeline row (satellite or permit evidence of work).
  - `listed_by`: only when a site has neither of those. The year is the earliest date a source had it listed: the earlier
    of `data_center_site.first_seen_on` (our first load that listed it) and `status_as_of` (the registry's
    `record_updated`). This date is an upper bound, because the site existed by then and may be much older. It is never
    shown as an opening, and `appear_precision` is `listed_by`.
  - `none`: no date at all. The site appears only at today's frame and fades in, and is never placed at a guessed year.

  The registry publishes no opening or completion date.

  | Basis | 27 Nov 2026, before #1428 | 27 Nov 2026, after |
  |---|---|---|
  | announced | 649 (217 to the day, 322 to the month, 110 year only) | 649 |
  | epoch_first_report | 79 | 79 |
  | listed_by | (not used) | 1,651 (all first listed in 2026) |
  | none | 1,651 (footnote only) | 0 |

  Every registry record's `record_updated` and first load fall in 2026, so the listed-by sites join the map at the 2026
  ("today") frame. Of the 2,379 sites, 2,307 have coordinates. The other 72 are Epoch sites with a street address only,
  and the legend shows them as "Not mapped". All 96 Epoch sites have an operating year, 20 of them projected (2027–2028).
- **Headline.** It counts every site, for example "2,379 data center sites on record across the country: 728 with a known
  start date, 1,651 listed by 2026 with no earlier date on record". It never says when an undated site began.
- **Phase in a year.** An Epoch AI site is proposed before its first dated row, under construction from it, and operating
  from its first row with a building operational; a year after this one is Epoch's projection and the screen says
  "projected". A registry site keeps its status today, because the registry has no history. The per-year totals are
  counted in SQL (`PHASE_SQL` in `api/routes/data_center_sites_timeline.py`); the dots use the same rule
  (`web_app/src/utils/siteTimeline.ts`), and a shared test fixture keeps them equal.
- **Drawing.**
  - Operating, under construction and cancelled sites with a start date are filled dots in their colour.
  - Planned sites (the data's own status word) are dashed outlines, and hatched in the strip.
  - A site with no start date on record (`listed_by` or `none`) is a small outlined square in its status colour, dashed
    when it is planned.
  - The legend counts the mapped sites in the frame by status. These counts sum to the mapped total, with a line for how
    many of them have no start date and a "Not mapped" line.
  - The strip stacks the start-dated sites by phase and draws the undated ones as an outlined block, so they never read
    as growth.
  - The caption says "Plus 1,651 sites with no start date on record (squares): listed by 2026, they may be older". Before
    that frame it says when they join the map.
- **Motion.** The timeline opens paused on its latest real year, and nothing moves until the reader acts: no dot fades or
  pops in on landing. Play runs the whole history from the first year. After a pause, or after the reader moves to an
  earlier year, Play carries on from that year. Leaving the screen stops it. Under `prefers-reduced-motion` there is no
  Play button and no pop-in: the slider and the "Earlier year" / "Later year" buttons step through the years.
- **On a phone.** The map, its key and the year controls are one figure and come first on the screen, ahead of the summary
  squares and the chart, so they are in view on landing; the rest waits behind "More on this screen". On a touch screen
  Play and the year buttons are 44 x 44 px and the slider is 44 px tall with a 28 px thumb. When the phone layout has to
  shrink the map to fit, the controls keep that size.
- **What a phone keeps and what waits ([#1724](https://github.com/getcommunityone/open-navigator/issues/1724)).** On
  landing a phone shows the screen's card, the headline, and the figure: the map's title, the map, its key, the year and
  the controls. Three things wait behind "More on this screen": the line under the headline (how a site gets its year,
  and that a site with no start date may be older than the year it is listed in), the counts by phase, and the strip of
  running totals with its notes. What a reader needs on landing is still on screen: the headline counts the sites "listed
  by 2026 with no earlier date on record", and the map's key shows their mark, an outlined square, beside "Start date
  not on record" (the key used to show a ring there, which matched nothing on the map). The line under the map's title, which says the title again, is not drawn on a phone.
  - The map is as tall as the room allows. It used to be capped at 17% of the window's height and then zoomed with the
    whole figure: 123px tall at 390 x 844. Now the phone layout shortens only the map until the figure fits, and zooms
    the figure only when the map is down to 140px. At 390 x 844 a state's map is 207 to 226px tall, and at that size
    nothing is zoomed. With the header's row of topic chips gone from a story's page (#1764) it is 260 to 272px.
  - A site's mark is at least 6px wide on screen, dot or square (`dotRadius` and `squareSide` in
    `web_app/src/utils/siteTimeline.ts`). It was 1 to 3px. The size is worked out from the map's size on screen, so it
    holds when the figure is zoomed.
  - A phone with the browser's own bars showing has about 664px. The controls and "More on this screen" stay above the
    bottom bar, the marks stay 6px, and the map gets what is left: 93 to 108px for a state and 87 to 90px for the
    country, with the figure zoomed to between 0.74 and 0.84 (measured December 4, 2026, in three engines). Before the
    header's row of topic chips was taken off a story's page on a phone
    ([#1764](https://github.com/getcommunityone/open-navigator/issues/1764), below) it was 60 to 77px and 36 to 56px.
    When the figure is too tall even at its smallest zoom, the fit shortens the map further before it lets the controls
    go under the bar: a reader can reach everything, and "More on this screen" shows the map at its full size.
  - Check: `node e2e/over-time-phone.check.mjs`, in three engines (run by hand, with the app running).
  - **Changed 5 Dec 2026 ([#1710](https://github.com/getcommunityone/open-navigator/issues/1710)):** the same check now
    also walks to Over time by the Next button (not `?screen=`) on Pixel 7 and iPhone 13, for a state and for the
    country. It fails unless the map, Play and the year label are in the window, the year is the resting year, no site
    animates before Play, Play, Earlier year and Later year are each 44 x 44px or more, Play changes the year and a second
    tap pauses it, and after Next then Back the timeline is at rest again. Run it with
    `node e2e/over-time-phone.check.mjs --base <app-url>` from `web_app/` (verified in Chromium only).
- **Tapping a site ([#1699](https://github.com/getcommunityone/open-navigator/issues/1699)).** A dot is small on a
  phone (6 px since #1724) and some are outlines only, so the map doesn't wait for a tap to land on one. A tap or click anywhere on the
  map counts every site drawn in that year whose centre is within 12 screen px of the pointer, which gives each site a
  24 x 24 px target. The pointer is placed from the map's box on the page and its viewBox (`pointerInViewBox`), not from
  the SVG's screen matrix: under the phone layout's zoom Firefox reports that matrix in zoomed units, and a tap landed a
  fifth of the map away. One site opens its record. Several open a list, "N sites here", nearest first, with each site's name
  and status; the reader picks one, and the map never opens the top dot for them. A tap with no site in reach closes an
  open record. In a state or city story the keyboard reaches each dot in turn, as before, and Enter opens that dot's own
  record. In the national story the dots are not in the tab order: the map is one tab stop, the arrow keys move to the
  nearest site in that direction (Home and End go to the westmost and eastmost), Enter or Space opens the site's record,
  and Escape closes the record, then leaves the site. The current site gets a focus ring and a screen reader hears its name
  and status (`aria-activedescendant` and a polite live region). Closing a record returns focus to the map. A screen reader's
  click on a dot opens that dot. *Changed 5 Dec 2026
  ([#1726](https://github.com/getcommunityone/open-navigator/issues/1726)): the national keyboard path above.*
  - *Where it shows.* On a desktop the record (or the list) sits inside the map's box, in the corner farthest from the
    tapped point, so nothing shifts and it is in view with the map. On a phone the map is too small to hold it, so it
    covers the whole figure, map and year controls, at reading size, with rows 44 px tall; a long list scrolls inside it.
  - *Focus and closing.* Focus moves to the record. Escape or Close shuts it and returns focus to the dot. While focus
    is in the record, Escape closes the record and not the story; once focus has left it, Escape closes the story, as
    with the lists that open from a count. Changing the year or place, or pressing Play, closes the record too.
  - *Source.* The record shows only what the site has, and ends with the source: "Source: Epoch AI" or "Source: US Data
    Center Registry (SueDataCenters.org)", then a link reading "Open on epoch.ai ↗" (the host of the link, so the reader
    knows it leaves CommunityOne).
  - *Check.* The choice is one function, `tapOutcome` (`utils/siteTimeline.ts`), with unit tests.
    `web_app/e2e/site-taps.check.mjs` taps a lone site and the densest cluster on two phone profiles and a desktop, in
    Chromium, Firefox or WebKit (`--browser`). It is run by hand, like the other e2e checks.
- **Records on the Sites screen ([#1700](https://github.com/getcommunityone/open-navigator/issues/1700)).** A square
  on the Sites screen opens that site's record inside the page, where it used to open the site's source in a new tab
  without saying so. The record is the same card the Over time map uses (one shared component, `RecordOverlay`): the site's
  name, its status, place and date, any detail lines, then the source line, "Source: Epoch AI · Open on epoch.ai ↗".
  - *Link rule.* The source's name is plain text, never the link. The link says which site it leaves to, opens a new tab,
    and is left out when the source's address has no usable host. A host can be added to `NO_LINK_HOSTS`
    (`utils/siteTimeline.ts`) so its pages are named but never linked. It holds `suedatacenters.org`: the owner decided on
    #1700 (2026-12-11) that the US Data Center Registry is named, never linked, because its pages carry a lawyer lead form. The record list under a short Sites screen follows the same
    rule: the site's name is not a link, and the source line follows its place and date.
  - *Touch rule.* A square is 13 px wide on a phone, under a fingertip, so a tap by finger or pen is placed by proximity,
    as on the Over time map: every square whose centre is within 12 screen px counts. One opens its record; several open a
    list, "N data center sites here", nearest first, and choosing a row opens that record. A mouse click, and Enter or
    Space on a focused square, open exactly that square. Arrow keys still move between squares.
  - *Where it shows.* Inside the chart's box, in the corner farthest from the square. On a phone it covers the whole
    figure at reading size. Focus moves to the record's heading; Escape or Close shuts it and returns focus to the square,
    and while focus is in the record Escape does not close the story.
  - *Check.* `web_app/e2e/site-squares.check.mjs` (same profiles and `--browser` flag as `site-taps.check.mjs`).
- **Small counts.** The shared display rule (`utils/displayFit.ts`) decides: 1–5 dated sites (or under 20 with one status)
  are a plain list with their year, status and source link, not an animation. A place with no site on record drops the screen.
- **Scope.** Sites narrow by state only, so a city's story shows its state and the screen says so.

### Recording coverage (#1348)

A story's counts are counts of our recordings, and some states have few. Under the basis line on the Overview and the
home hero, a small line states the scope's recording coverage from `GET /api/coverage/recorded-meetings?state=&city=`
(`recorded_meeting_year`): "From recordings of 29 Florida local governments (1,035 meetings). Many Florida governments
aren't in our recordings yet." Phones show the short form ("Recorded: 29 FL governments, 1,035 meetings."). It renders
nothing until the real counts load. There is no "29 of N": the `jurisdictions` mart counts census places, census-designated
places included, as cities (Florida: 956 "cities" against about 411 municipalities), so it is not a reliable count of local
governments. A denominator can be added once a Census of Governments count is loaded.

### Start, short titles, swipe and the phone Back (#1234, 26 Nov 2026)

- **Start opens the story on Overview** (since #1282 there is no cover, so a plain link opens it too). Every link that already means "start" (home's **Start the data center
  story**, the home topic cards' Start, the **Start** on each `/stories` card) goes to `/stories/<topic>?…&screen=overview`
  (`storyStartHref` in `utils/storyNav.ts`), so the reader lands on the Overview and does not press Start twice. A plain
  link (a shared URL, the topic picker, **Next story**) opens Overview unless it names a screen. The home map's drill-down
  carries `screen=overview` and its navigation state (#1213, #1367). `?screen=<id>` deep links open that screen, and a progress segment pressed while the place's
  data is still arriving re-aims at the screen it names once the page settles (#1208).
- **"Hates" and "loves" need a strong lean** (#1711, #4364, owner 17 Dec 2026): the public spoke in at least 20 meetings at that
  scope and at least 75% of them leaned one way. A smaller majority reads "mostly opposes" or "mostly supports" (or the
  topic's own words). The method note behind "How to read this map" says so. See
  [Story captions](../development/story-captions.md#decision-3-dec-2026-1711-hates-and-loves-only-for-a-strong-lean).
- **The same rule at every level ([#1781](https://github.com/getcommunityone/open-navigator/issues/1781)).** A strong
  verb also needs recorded decisions that did not go the other way more often than the public's way. Where more of a
  place's decisions went the other way, the title reads "is divided on", for the nation as for a state. A town shown its
  state's title never gets a strong verb. On December 4, 2026
  the nation's public was against in 283 of 341 meetings where it spoke and 7 of its 12 recorded decisions went for data
  centers, so the home page reads "America is divided on data centers." where it read "America hates data centers.";
  the examples below that quote the older title are history. See
  [Story captions](../development/story-captions.md#decision-4-dec-2026-1781-one-rule-for-the-strong-verb-at-every-level).
- **Titles are the short conclusion only** ("America hates data centers."), with no counts and no "AI reading" text;
  at a place whose own reading is too thin, the title is the broader conclusion and the line under it starts with the
  place, which is the place control. The Overview never repeats the title. Details, wording and before/after:
  [Story captions](../development/story-captions.md#decision-26-nov-2026-1234-the-title-is-the-short-conclusion-only-no-ai-reading-text).
  This replaces the title examples in the rules below (they keep their order and thresholds).
- **Swipe between screens on a touch screen** (owner: "It should swipe left to toggle"): swipe left = next screen (on
  the cover, start), swipe right = previous. It needs a mostly sideways move (50px or more, 1.5 times more sideways than
  vertical, within 0.8s), so scrolling up and down never turns a screen, and it is off inside maps, charts, the place
  dialog and form fields (`useSwipeNav` in `web_app/src/hooks/useSwipeNav.ts`, shared with the topic stories). The git
  history shows no earlier sideways swipe in the story (the phone has moved by vertical scroll snap since #921), so this
  is new behaviour, not a restored handler.
- **The phone bottom bar has Back** (owner: "On phone back button is missing"): a round 48px ← left of the progress,
  named "Back: [previous screen]", hidden on the cover and the first screen. Desktop keeps the inline Back.
- **Close top right, Next bottom right, nothing else** (decision 27 Nov 2026; owner: "I think a right Next green button at
  bottom right always visible. The two buttons is confusing." and "This is confusing. We should have consistent Close in
  top right, probably move change state elsewhere, have Next in bottom right and move Next story somewhere super subtle
  so it doesn't cause this. Just make Close go back to home and pick next story."). This reverses #1199's removal of the
  × and replaces its Start-only cover:
  - **Close (×)** sits in the top-right corner of the story's sticky bar on every screen, 44px, named "Close story"
    (`StoryClose.tsx`, through `ScopeBar`'s `close` prop; shared with the topic stories). It goes to the home page with
    the place kept and the same story card shown (`/?state=&city=[&story=]#data-stories`, `storyCloseHref`). Escape
    closes too, unless a dialog is open.
  - The bar drops **← Data stories** and the **Showing: [place] · National only** row. The title's place control
    ("[Texas ▾] hates data centers.", or the subhead's when the title names a broader place) is the page's one place
    switcher.
  - **One green Next →** is fixed at the bottom right of the window on every screen, desktop and phone (inside the
    safe-area insets, 48px tall; `StoryNextButton.tsx`, shared). On the cover it starts the story (landing on the
    Overview); on a screen it goes to the next screen. On the last screen it is a quiet outlined **Done** in the same
    place, which closes the story: the story ends there. The cover's **Start / Next story** pair is gone, the screens'
    inline Next buttons give way to it (Back, Skip and **See every data center record** stay) and the floating bar
    (`FloatingNext`) no longer shows on the story. The page leaves 96px under its last content on a wide screen (the
    phone bar's height on a phone), so it never covers anything; on a phone it sits at the right end of the bottom bar,
    which keeps Back and the progress dots.
  - **Next story** is gone from the cover and the screens; after the last screen there is at most a small plain-text
    link, "Another story: Guns". The home page is where readers pick the next story: the home story cards keep one
    primary **Start the [topic] story →** and no Next story link.
  - `e2e/story-nav.check.mjs` (1440x900) and `e2e/story-flow.check.mjs` (Pixel 7, iPhone 13, 1440x900) check Close at the
    same top-right box and Next at the same bottom-right box on the cover and every screen, Done on the last screen, and
    that Close and Escape go home with the place kept.

### The title states the place's strongest statement (#993, #1125)

**Votes, speakers and the topic control (#1290).** A recorded vote counts by which way it went for data centers (a passed
moratorium is against), and the votes lean a way only with two thirds of the decisions. Where our captions hold public
comments but no side is counted, the page says so ("no speaker’s side is recorded …") and the **Public comments** figures show a
dash, not 0. The topic control is the noun in the title ("Not enough recorded activity on [data centers] to say.", "America
mostly wants [water fluoridation] ended."), never in brackets. On a phone every screen fits above the bottom bar; what doesn't
fit waits behind **More on this screen**. Details:
[Story vote direction, speaker sources and phone fit](../development/story-vote-direction-and-phone-fit.md).

The story's title, and the caption on each **Browse topics** tile on the home page, is the strongest statement the record
supports for the topic and the place in scope (`?state=&city=`), with the place and topic still clickable on the story. The
caption picker (`web_app/src/utils/storyCaption.ts`) reads `GET /api/topics/{topic}/caption-facts` for exactly that scope
and tries, in order:
0. **The place's conclusion, in the topic's words** ([#1200](https://github.com/getcommunityone/open-navigator/issues/1200)).
   Once enough meetings where the public spoke have an AI reading (50 nationally, 10 in a state, 3 in one place), the
   title states the majority position with the count: **"In Ohio, most meetings that took up gun control favored gun
   limits: 41 of 63 where the public spoke (AI reading)."**, **"America hates data centers: the public was
   against them in 283 of 341 meetings where it spoke (AI reading)."** ("hates" only for data centers, Flock and license
   plate readers, and pickleball, and only when the public spoke in at least 20 meetings and at least 75% leaned against;
   "loves" is the same on the for side, and a smaller majority reads "mostly opposes" or "mostly supports", #1711), or **"Ohio is divided on …"** when no side has more than half. A place too thin of its
   own names the broader scope that has a conclusion. With too few readings the rules below apply, and the line under
   the title says how many meetings have a reading so far ("20 of 7,623 meetings have an AI reading so far; …"). The
   words come from `utils/topicPositions.ts`; see [Story captions](../development/story-captions.md).
1. **"[America] mostly opposes [data centers]."** when the public was read as confidently against in enough meetings (an AI
   reading: at least 50 nationally, 10 in a state, 3 in one place). Since #1711 (3 Dec 2026) counted speakers alone no
   longer give a stance title, and "hates" needs the strong lean described above (this legacy rule has no share to test,
   so it never says it). "Hates" is only for data centers, Flock and license plate readers,
   and pickleball; every other topic says plainly what the AI reading found, on the same counts: **"In 81 meetings, the
   public mostly opposed water fluoridation."**, or in a place **"In 12 meetings in Arizona, the public mostly opposed
   short-term rentals."** (gun control: "the public mostly opposed local gun-control measures"), and leads with "is divided" instead when that passes too
   ([#1182](https://github.com/getcommunityone/open-navigator/issues/1182),
   [#1190](https://github.com/getcommunityone/open-navigator/issues/1190)). The basis line under it reads "In 283 meetings
   across 32 states, the public mostly opposed data centers (AI reading of each meeting's transcript)." No title, legend
   or hover card says "leaned": the owner found it unclear (#1190).
1a. **The broader scope the map colours** ([#1182](https://github.com/getcommunityone/open-navigator/issues/1182)). When the
   place's own AI reading is too thin for rule 1, the title says what the map beside it shows: the nearest broader scope
   whose reading passes rule 1 (the state, then the country), named, with the place's own count after it. At
   `?state=AL&city=Tuscaloosa` the home title reads **"America hates data centers; Tuscaloosa, Alabama brought them up in
   2 meetings."** (Tuscaloosa has no confident public-against meeting and Alabama 6, under the state floor of 10), and the
   basis states the place's own reading truly: "Of Tuscaloosa, Alabama's 2 meetings with an AI reading, none had a public
   mostly opposed." (or, for Alabama, "Of Alabama's 71 meetings with an AI reading, 6 had a public mostly opposed, under the
   10 a title of its own needs."). A topic without "hates" reads the same way: "Across America the public mostly opposed
   water fluoridation; Tuscaloosa, Alabama brought it up in 2 meetings." A state or national claim is
   never put under a city label without naming its scope. The broader readings come from `wider` on caption-facts.
2. **"[America] is divided on [data centers]."** when officials sided against the public in at least 10 meetings (an AI
   reading; the basis says "In 23 meetings across 10 states, officials backed data centers while the public pushed back
   (AI reading).") or counted speakers split with both sides substantial.
3. **Volume with state differences.** "[California] took up [short-term rentals] in 570 meetings, more than any other
   state.", or for a near tie "California and North Carolina took up guns most: 659 and 585 meetings."; "...the 2nd most of
   any state."; for a city "...more than any other place in Florida.". There is no per-resident claim: meeting coverage
   varies too much by state.
4. **Plain volume.** "[Florida] took up [short-term rentals] in 47 meetings."
5. **The question**, when nothing is on record. Guides with no meeting record (starting a nonprofit, insurance) always
   show their question, and their tile keeps its blurb.

The home story card uses the same title. No title or basis line ever states a zero.

The home story card fits one laptop screen ([#1176](https://github.com/getcommunityone/open-navigator/issues/1176)). Its
title is at most about 46px (three or four lines beside the map; a two-clause title over 60 characters is set at about
36px), and right under the subhead and basis line come the topic-named **Start the [data center] story for [place] →**
(national: no place; `storyStartLabel` in `storyCaption.ts`, [#1182](https://github.com/getcommunityone/open-navigator/issues/1182))
and **Next story: [title] →** (the same `nextStoryLink` as the end of a story, carrying the place),
then the map hint, "Pick a state on the map to open its story." (it said "Showing Tuscaloosa, Alabama." first until
[#1206](https://github.com/getcommunityone/open-navigator/issues/1206): the title's place control now names the scope).
Every topic card has Next story, not only data centers.

**The place in the home title is a place control** ([#1206](https://github.com/getcommunityone/open-navigator/issues/1206);
owner, 26 Nov 2026: "This was better when there was a subtle drop down to choose national or state to change location in
title."). On every home story card (data centers and each topic story) the place in the title is a subtle inline control,
in the title's own font with a dotted teal underline and a small ▾: **"[America ▾] hates data centers."**,
**"[Tuscaloosa, Alabama ▾] brought up …"**. In the broader-scope title (rule 1a) the control is the place the reader
chose, the second place: **"America hates data centers; [Tuscaloosa, Alabama ▾] brought them up in 2 meetings."** A
national title whose place is not the country (rule 3 naming the leading state, or "In 81 meetings, the public mostly
opposed …") is led by **"In [the United States ▾], …"**, so the title always names the scope in effect and stays one
sentence. The words are the shared caption's (`pickCaption` / `captionText`), unchanged; `splitCaptionAtPlace`
(`web_app/src/utils/captionPlace.ts`, with tests) only says where the place sits in them. The control opens the story
pages' place dialog (`PlaceControl`, `themeClassName="home-place"`, styles in `web_app/src/styles/home-place.css`): place
search, one-click **The United States** and **All of [state]**, **Use my location** and a state list, as a bottom sheet
on a phone. A pick changes the home scope the way the header's place control does (`usePlacePick`): a city or a state
becomes the saved location and the home level follows it (City or State), so the header label, the title, the map
highlight and the Browse topics captions move together; **The United States** sets the home level to National and keeps
the saved place (as the level menu's National does), so the header still names your place. On a phone the control stays
inline; its tap target is at least 44px tall, drawn outside the text so the title's line height does not change.
The map is capped at 60% of the screen height so it never pushes the card below the fold. At 1366×768 the buttons and
the scope line are in view for the national and a city scope, and on a phone the buttons stack full width.

**The same two buttons open every story** ([#1182](https://github.com/getcommunityone/open-navigator/issues/1182)). The
stories hub's button names its topic too. Since #1224 (owner, 27 Nov 2026) a topic story's cover has no buttons of its
own: its one green Next at the bottom right starts the story (see "Topic stories, screen by screen"). On the Data Center Story the subhead, basis line, both buttons and the numbered points are
the story's opening screen, under the sticky title and progress bar and in normal flow, so they scroll away and the
sticky bar shrinks to the title and progress on every later screen; **Start** goes to the Overview. The buttons share
`web_app/src/styles/story-actions.css` (`.home-story-actions`, `.home-story-start`, `.home-story-next`); on the story
pages the folio house style squares their corners. A topic card on the home page now draws its map from the AI reading
of meetings (the topic story's four-colour split) whenever a reading exists, so a lean title and the map beside it agree;
with no reading yet it stays the plain meetings map.

The data-center home card no longer shows the three numbered points, on any screen size (owner, 26 Nov 2026: first on
phones, then "remove the numbered bullets even in desktop too much real estate";
[#1182](https://github.com/getcommunityone/open-navigator/issues/1182)). The card is the title, subhead, basis line, the
topic-named Start button and Next story, the scope line and the map, with the top of **Browse topics** in the first
laptop screen. Nothing else on the card states the points' counts; they stay on the Data Center Story's opening screen
(`storyHeroPoints` in `heroPoints.ts`). The home-only icon set (`heroPointGlyphs.tsx`) and the card's scoped positions
query went with them.
A small line under the title gives the numbers behind it, and says when coverage varies by state. Every number is a real
count for the scope; missing data falls through to the next rule. Thresholds and the reasons for them:
[Story captions](../development/story-captions.md).

### One title, with a scoped subhead and numbered points (#1134)

*(Since #1234, 26 Nov 2026: the Overview no longer repeats the title; it leads with its own count of the record. See above.)*

The home hero, the story header and the story's Overview screen state the **same** caption for the page's scope, from
`pickCaption`. On the Overview, any caption but the bare question (hates, divided, state comparison, meeting count) is
the headline and the meeting count moves to the line under it ("A data center came up in 71 meetings in Alabama. First,
where are they?"), so the Overview never makes a different or stronger claim than the title. Only when the title is the
question does the Overview fall back to its speaker-lean or meeting-count headline (#1115). The national "hates" basis
names the states the meetings span: "In 283 meetings across 32 states, Jev (an AI classifier) read the public as mostly
against data centers (AI reading)." (`public_against_states` on caption-facts). On the home hero at a state or city
scope, the numbered points wait for the place's own figures, so national figures never flash first. Hand counts in a basis always name their scope: "29
speakers counted by hand in 4 states: 18 against and 3 for." (`speakers.states` on caption-facts), never "nationwide".

Under the title, the hero and the story's opening both show:
- **a subhead about the caption's scope only** (`captionSubhead` in `storyCaption.ts`): the story's national line only
  with the national "hates" caption; for a place a sentence about that place (for example "At local meetings in Arizona,
  the public has mostly spoken against data centers."), never a national claim;
- **the basis line** from the caption;
- **three numbered points**, on the story's opening screen only (the home card dropped them, #1182) (`storyHeroPoints` in `heroPoints.ts`, from `GET /api/data-centers/positions`): each uses
  the place's own figure where it is above 0 (`scope_lean_totals`, the AI-reading totals narrowed by `state` and by `city`
  as a substring of the meeting's government name: "6 meetings in Alabama where the public mostly opposed data centers (AI reading).")
  and otherwise the national one (`lean_totals`), starting **"Nationally:"**. Point 1 is a short form, so it doesn't
  repeat the basis line word for word.

"Supported" and "mixed" readings are never evidence for a title: hand checks found them unreliable (served as
`lean_totals.public_for_meetings` / `public_mixed_meetings` for audit; see
[Data center meeting lean](../development/data-center-meeting-lean.md)).

### No zero clause in a title (#1134)

A title or point never states a zero ("0 asked a question", "and none about operations jobs"). Zero clauses are dropped
and the rest are joined plainly, larger side first where that reads better: "Of 6 people who spoke on a data center item
at local meetings in Texas, 2 spoke for it and 1 against." Questions and speakers who took no side go in the line under
the title, only when there are any ("3 took no side."). With no one for or against, the title says only how many spoke.
Recorded votes and jobs claims follow the same rule ("Votes cast: 5 for, in 1 decision."). The helper is
`countClauses` in `web_app/src/utils/clauses.ts`.

### Statements along the way (#981)

The contested screens (Sites, Projects, Jobs promised, Concerns, Said in meetings, On the agenda, Company meetings) each ask, under the headline, the statement their record is about, with **Agree**, **Disagree** and **Not sure**. A screen with no record for the place asks nothing. Answers are saved as before (`/api/stance/responses`, anonymous player id), and you can change one.

After you answer, **Where you sit** shows:
- **Readers:** one bar from Agree to Disagree with a **You** marker, for the most specific place that has reached the minimum sample (your community, then your state, then the country). Below it, the page says how many have answered and how many are needed, and shows no split.
- **Speakers at meetings:** shown only where agreeing clearly lines up with one side (for example "The jobs a data center brings are worth what it asks"). One bar from **Spoke for** through **asked a question or took no side** to **Spoke against**, from the real speaker counts for the place, with **You** on the side your answer lines up with, and the same in a sentence. Statements that don't lean (such as "Local officials discuss data centers enough") show no speaker bar, because mapping that answer onto speakers for or against data centers would be invented.

The separate Data Center Challenge is retired: `/challenge/data-centers` (and `/play`) open the story, keeping the place.

#### The minimum sample

A group's split is shown only when at least **30** people in that group have answered the statement (the API setting `STANCE_MIN_SAMPLE`). Below that the page says how many have answered so far and how many are needed, and never shows a split. **Where you sit** names the group its bar uses (your community, your state or the country), and the sentence under it says the same group.

#### Privacy

Your browser makes a random id and keeps it in local storage under `on_stance_player_id`. That is the only thing stored about you in the browser. The server stores your id, the statement, your answer and the state and community you chose. It does not store your IP address, name or email. The rate limiter keeps only a hash in memory.

## Sources and limits

Every chart has a caption that names its source and what it counts. The numbers are real counts from the CommunityOne Navigator warehouse through the `/api/data-centers/*` endpoints. If a chart has no data, the screen says "No data available" and asks no statement.

- **Meeting records are not a survey.** The charts count what appears in local meeting records (transcripts, agendas) and in news and company announcements. They do not measure what the public thinks.
- **Charts follow your place as far as their source allows.** With a state they are for that state; with a community they are for that community wherever the source can narrow to one. Data center sites are listed by state, so that chart stays at the state, and its sentence and caption say so. With no state they are national, and the caption says which.
- **Dot charts draw one dot per record,** up to 500. When there are more records than dots, the caption says "Showing the most recent 500 of N" and the group percentages are shares of the dots drawn. A dot with a link opens the source record (a meeting recording at the moment, an agenda document, an article, a site's source page).
- **Ranked bars show a count and a share of the counted total.**
- **Site data** comes from Epoch AI and the US Data Center Registry (both CC BY 4.0), each site credited to its own source. Sites no longer listed by their source stay in the list.
- The dots are small. Use the arrow keys to move between them and the data table under each chart for the group counts.

An old link to `?screen=turn` opens the last screen. An old link to `?screen=question` opens **Overview**.

### The question, after the record

The story does **not** open on its question. After the overview and the rest of the record, the last screen says "You've seen the record. Where do you stand now?" and asks the topic question, worded for the place. The answers are **Yes**, **No** and **Pause for now**; one line under them says a pause is a moratorium (no new approvals until the rules are settled).

There is no separate **Where?** screen any more ([#1134](https://github.com/getcommunityone/open-navigator/issues/1134)): the place picker is in the title sentence, and the Overview shows the question worded for the place and your answer before reading, if you gave one. An old `?screen=scope` link opens the Overview.

After you answer on the last screen it says whether your answer changed when a prior answer is on record ("You said No before. Now you say Pause for now.", "You said Yes both times.", or that you had no earlier answer). Then it shows how readers of the story answered for the country, your state and your community, as stacked bars: Yes in navy, No in ochre, Pause for now in a neutral grey (teal and red are kept for what speakers said, [#1674](https://github.com/getcommunityone/open-navigator/issues/1674)), each with its count and percentage written out and your own answer marked. Then it offers **See every data center record**.

- Answers are stored once per reader for the question (an optional earlier "before" if one exists, and "after" on the closing screen). Picking another answer replaces the stored one.
- An answer is stored with the place showing when you give it. Broadening back to the country changes nothing stored.
- A group with fewer than 30 answers shows "Not enough answers yet (N so far, 30 needed)" and no bars, exactly as the challenge does. Nothing is ever seeded: with no answers every group says so.
- The results are how readers of this story answered. It is not a poll, and the page says so next to the results.
- Nothing on these screens implies a right answer.
- If the question cannot be loaded the screen says so and the story can still be read.

The question and its answers come from the topic's pack (`question` in `api/stance_packs/data_centers.json`), so the wording and the option ids live in one place. The pure logic (the wording for a place, whether the answer changed, the bar maths for any number of options) is in `web_app/src/utils/storyQuestion.ts`, with its tests. The screens are `QuestionScreen`, `ScopeScreen` and `VerdictScreen` in `web_app/src/components/stance/StoryVoteScreens.tsx`, and the bars are `ChoiceBars.tsx`.

### How the screens move

The engine is the one the challenge uses (`web_app/src/components/stance/useActs.ts`). The story uses two of its modes (`data-mode` on the page), and a third way of showing them under reduced motion:

| Mode | When | What happens |
| --- | --- | --- |
| `pinned` | 768 pixels or wider, motion allowed | Each screen is pinned and scrubbed by the scroll: its word card slides in, the chart builds, the headline's words rise out of their masks one after another, and the screen dims and lifts as it leaves. The scroll glides to the next screen and one gesture never passes more than one. |
| `snap` | Narrower than 768 pixels, motion allowed | Each screen is exactly one frame tall (`100svh` less the two bars at the top and the story bar at the bottom) and the page uses the browser's own scroll snap with `scroll-snap-stop: always`, so a swipe lands on the next screen and stops there. As a screen arrives its headline's words rise out of their masks, its blocks rise in one after another and its chart draws; as it leaves they fade and lift; coming back plays the entrance again. |
| `snap` with `data-fade` | **prefers-reduced-motion** on, at any width | One screen at a time, as on a phone. A screen cross-fades in when it arrives and its dots appear one after another. Only opacity changes: nothing slides, scales or drifts, and nothing loops. Moving on is a jump, not a glide. |

Reduced motion is not only a setting people choose. On Android, battery saver and "Remove animations" both turn it on, so a phone in battery saver gets this version. Before #930 that version was a plain stacked page with nothing animated, which read as a page that was not working. The challenge still uses the plain `stacked` mode under reduced motion.

A phone gets scroll snap, not the pinned engine. Pinning with ScrollTrigger and Lenis depends on the page's own scroll position being rewritten every frame, which fights a phone's touch momentum and the address bar changing the window height. Scroll snap is the browser's own mechanism, so momentum and the address bar are its business, and the screens are sized in `svh` so they do not jump when the bar hides. A screen whose content cannot fit scrolls inside its own block, never the page inside a screen: you scroll to the bottom of that block first, and the gesture stops there: the block does not hand it on to the page (`overscroll-behavior-y: contain`), so reaching its end never changes the screen. Use Next, Back, a key, a progress segment or a sideways swipe to go on. A phone screen that fits still moves by one vertical swipe. With a mouse wheel or trackpad on a narrow window, one wheel gesture moves exactly one screen, except over a block that scrolls. A change of place (a map pick, the place picker, the header's National) starts the story over on its first screen, Overview, and writes `?screen=overview`; home and in-story map drill links carry `screen=overview` too ([#1367](https://github.com/getcommunityone/open-navigator/issues/1367)). A fresh load that names both place and screen (for example `?state=AL&screen=sites`) still opens that screen. The long screens' own scrollers go back to the top. `ScrollToTop` never moves the scroll on a story (`/stories/<story>`), on a link or on Back, so it cannot fight the story's own land. An open bottom sheet (a KPI drill-down) or dialog owns the wheel, touch and keys: the story behind it stays on its screen while it opens, scrolls and closes (`?screen=` is unchanged; `web_app/e2e/story-scroll.check.mjs`).

Changed 5 Dec 2026 (#1759): the scroller collects the screens' elements when it is set up, so it is now set up again whenever the set of screens changes (their ids, in order), not only their number. A change of place that drops one screen and brings in another no longer leaves it holding detached elements. On a phone the elements are collected and observed again; no screen is remounted.

The story's motion is calm: rises, fades and a steady filled button, with no bounce. The challenge shares the same engine and layout and adds its own livelier touches (see its page).

### The state drill-down transition (#1195)

On the Overview, picking a state on the national box map (a click, a tap, or the **Show one state** select) no longer swaps the map in one jump ([#1195](https://github.com/getcommunityone/open-navigator/issues/1195)). The state's boxes lift (they grow a little and cast a shadow), then fly from their national places and re-form into the state's county box map, each easing in (exponential ease-out) to one county box, centre first with a small stagger; the other states' boxes fade and drift outward. Colours cross-fade from the national teal to the county colours as the boxes land. It takes about a second. **United States** plays the same motion backwards. Opening a state's story from the home map plays it on arrival, from the national layout: the home map's link carries a one-time navigation flag (not a URL parameter), cleared from the history entry once used, so a refresh or Back does not replay it.

Nothing is invented. The state has far fewer boxes on the national grid than on its county grid, so each county box flies from the national box nearest it on the map: one of them carries that box, the others spawn from it small and clear and grow in, and a national box with no county box under it fades where it stands. Every box that lands is one of the county map's real boxes, at its real place, size, colour and opacity (read from the county map itself), and when it is over the real map shows again.

It is drawn on a canvas over the map (`MapDrill.tsx`); the map stays in the page underneath, transparent for that second, so focus never moves, nothing extra is announced, and the map's keyboard navigation and data table work as before. A click or key press during it jumps to the end. With **prefers-reduced-motion** on there is no animation: the map swaps at once, as before. While the county counts are still loading, the state's boxes stay lifted on the national map and the flight starts when the county map is ready (it gives up after ten seconds and just shows the map). On a phone the county map is taller than the national one, so part of the flight lands below the fold. The layout math is the pure helper `web_app/src/utils/boxMorph.ts`, with tests. Design note: [State drill-down box transition](../development/story-drill-box-transition.md).

### Shortcuts: what most readers came for (#4256)

Every story has one row of shortcuts near the top: **Overview · Near me · Coming up · Take action · Sources**. Each opens a
screen the story already has, at its own address (`?screen=`), so it can be shared. A shortcut shows only when the story has
that screen for its place. No screen was removed: the segments and the phone's list of screens still reach every one.

- **Near me** is not a screen. It sets the story to the town the reader saved, or opens the place control when none is saved or
  the story already shows it. It reads no device location.
- **Take action** opens "What you can do".
- **Sources** opens the meetings the story is counted from: "What was said" on a topic story, "Said in meetings" on data centers.

On a phone the row is 44 px tall and scrolls sideways inside itself. The open one is `aria-current="step"`. The list is
`SHORTCUT_SCREENS` in `utils/storyShortcuts.ts`; the component is `StoryShortcuts`. It also sends `story_started` and
`story_completed` ([Analytics events](../development/analytics-events.md)).

### Progress, and the next step

A strip of segments along the lower edge of the top bar has one segment per screen. The one in view fills, the ones behind it stay filled, and the words beside it say what is left ("Seven to go", "One to go", "Last one").

*(Data Center Story since #1234, 27 Nov 2026: the fixed bottom-right Next and the top-right Close replace this bar; see above.)* Every screen has one primary action: the three answers on the question and the last screen (then **See every data center record** once you have answered), and **Next →** everywhere else. On a wide screen, when that control is not in view, because it is below the fold or inside a block that scrolls, a bar pinned to the bottom of the window shows the same action, with a quieter **Back** beside it from the second screen on. It presses the real control, so there is one behaviour and one name. The bar is left out of the tab order and hidden from screen readers, because the real control is still in the page for them. The bar is `FloatingNext.tsx`; a screen marks its primary action with `data-primary`. On the hub the same bar carries **Start** whenever the card's own button has scrolled out of view, for example when you are reading the counts.

### What a story shows of the site's header on a phone (#1764)

Under 768px, while a story is on screen, the header shows its first row only: the logo, the place control and the
account button. The row of topic chips under it is not drawn. The story's own bar, right below, chooses the place and
the topic ("Oregon ▾ talked about data centers ▾"), and with the chips above it the two bars took 158px before a screen
of the story started. Without the row every screen of every story has 53px more: the header is 49px where it was 102px
(measured December 4, 2026 at 390 wide, in three engines).

- The rule follows the story's bar, not the address. The bar marks itself (`data-story-bar` in `ScopeBar.tsx`) when it
  carries the place and topic controls, and one CSS rule in `SiteHeader.tsx` leaves the row out while a bar so marked is
  in the page. A story's address with no story behind it (still loading, failed, or mistyped) has no bar and keeps the
  chips.
- The row is still drawn on the home page, on the list of stories and on every other page, and on a story from 768px up.
- The story reads the header's height (`--hdr`, set in `useStoryScreens.ts`), so its screens start right under its own
  bar, also when a reader comes into the story from the home page without a reload.
- What a reader gives up inside a story on a phone: the chips are not only the stories. The story's bar lists the topics
  that have a story; the chips also carry trending topics with no story yet (drawn with a +, they open a search). To
  reach one of those, close the story: the home page has the chips.
- Check: `node e2e/story-header-phone.check.mjs`, in three engines (run by hand, with the app running).

### Story navigation: one exit, one progress indicator, the next story (#1102, #1192)

*(Superseded in part by #1234, 27 Nov 2026: Close (×) is back top right as the one exit, "← Data stories" and the cover's Start / Next story pair are gone, and one fixed Next sits bottom right. See "Close top right, Next bottom right, nothing else" above.)*

**Simplified 26 Nov 2026 ([#1192](https://github.com/getcommunityone/open-navigator/issues/1192)).** A live-site audit
counted six navigation devices on the Data Center Story's opening screen (Start, a floating Next, a numbered 1–11 rail,
the segmented progress bar plus a thin fill bar, "← Data stories" and an unlabelled ×), and on a phone the progress
showed twice (top bar and bottom bar). Now:

- **On the cover, Start is the only forward action.** The floating **Next** (wide screens) and the bottom bar's **Next**
  (phones) are hidden while the cover's **Start the [topic] story →** button is in view, and appear from the Overview on.
  (The phone bar's Next on the cover also skipped the Overview, moving on from screen 0 before it was seen.) **Next
  story: [title] →** stays beside Start, both in the first screen at 1366×768, 1440×900 and on an iPhone 13.
- **One progress indicator per device.** Wide screens keep the segmented bar under the title and drop the numbered rail
  and the thin fill bar. The bar was kept rather than the rail because it sits in the sticky title bar the reader already
  looks at, it says what is left in words ("Ten to go"), and the rail took a 56px gutter from every screen and floated
  away from the title. Its segments are now buttons: each is named "N of M: [screen word]" ("3 of 11: Sites"), the
  current one is `aria-current="step"`, and a click goes to that screen (`ProgressPips` with `onJump`, a `nav` named
  "Story screens"). Phones keep only the bottom bar's dots and "N to go"; the top bar shows no progress there.
- **One exit.** The × ("Close story") is gone from the Data Center Story and the topic stories. **← Data stories** (to
  `/stories`, keeping the place) is the single way out, at least 44px tall on a phone; the topic stories gained it.
- **Topic stories' basis line** names the runner-up as "Then Ohio, 399 meetings." instead of "Next: Ohio, …", which read
  like a navigation link (`storyCaption.ts`), and "Counted from local meeting recordings and transcripts…" shows once in
  the first screen (the separate line is left out when the basis already says it).
- **The numbered points stay on the cover.** They sit under the two buttons, so they never push Start or Next story out
  of the first screen (Start and Next story end at about 412px of 768 on a 1366×768 laptop and about 435px of 664 on an
  iPhone 13).
- **No map beside the cover text.** The Overview screen, one Start away, is that same national map (or the state's county
  map); a second interactive copy on the cover would repeat the figure and add a second place picker, the opposite of
  this simplification. The cover keeps its empty right side on wide screens.

`web_app/e2e/story-nav.check.mjs` now checks the cover first (no floating Next beside Start, one progress indicator, no
×), then presses Start and checks that Next and Back line up on every screen.

The story shows how far you are and where it goes next ([#1102](https://github.com/getcommunityone/open-navigator/issues/1102)). None of this changes a screen or a map: every control below moves with the story's own screen navigation (the same `goTo` as **Next →** and the keys), so landing on a screen from the address (`?screen=`) works as before.

| Where | What | Behaviour |
| --- | --- | --- |
| Wide screens (768 pixels or wider) | The segmented bar along the lower edge of the sticky title bar, one segment per screen, with "N to go" | The screen in view and those behind it are filled. Each segment is a button named "N of M: [screen word]"; the current one is `aria-current="step"`; clicking goes to that screen. It is a `nav` named "Story screens" and the story's only progress indicator on a wide screen (#1192 removed the numbered dots on the left edge and the thin fill bar along the top). |
| After the last screen, every width | A full-width **Next story** card | It fades in as it comes into view (opacity and a short rise; opacity only under reduced motion). It reads "Next story: Short-term rentals →" while there is a following live story, and "All data stories →" (to `/stories`) at the end of the list; the list does not wrap. The link keeps the place (`?state=&city=`). Scrolling on past the last screen reaches it: the scroll no longer pulls back onto the last screen once you are past it. |
| Phones (narrower than 768 pixels) | A bar fixed to the bottom of the window, above the safe area | The phone's only progress indicator: compact progress dots with "N to go", and one prominent **Next** (hidden on the cover, where **Start** leads on): it goes to the next screen, and on the last screen it becomes **Next story** (or **All stories**). Each screen is shortened by the bar's height and the page has bottom padding of the same height, so the bar never covers a screen's controls. On phones it replaces the floating bar and each screen's own **Next →** (Back and the answers stay in the screen). |

The order of live stories is the home page's: the stories registry (`STORIES` in `web_app/src/utils/dataStory.ts`), then the topic stories (`/stories/short-term-rentals`). Stories still "coming soon" are never linked. The pure helpers (next live story, the progress share, which dot is current) are in `web_app/src/utils/storyNav.ts`, with tests; the components are in `web_app/src/components/stance/StoryProgress.tsx` (bottom bar, next-story card) and `ProgressPips.tsx` (the wide-screen segments).

### Moving between screens

Every screen of the record ends with a quieter **Back** at the left and the primary **Next →** at the right, the same kind of button as the hub's **Start the story** ([#964](https://github.com/getcommunityone/open-navigator/issues/964)). The button shows only "Next": the next screen's name ("Next: Public comments") is its accessible name and tooltip, because as the visible label it read like a heading and confused readers. Every screen uses the one nav row (`ScreenNav.tsx`, [#1138](https://github.com/getcommunityone/open-navigator/issues/1138)), including the question and last screens. On a wide screen the row is pinned to the bottom of the left column, so **Back** and **Next →** sit at the same place and size on every screen whatever the text or chart height. The first screen has no Back and keeps Next in that spot; on the last screen **See every data center record** takes Next's spot (same right edge, top and height) once you have answered. Because the inline row is always in view there, the floating bar does not appear beside it. Phones keep the row in the flow, with the bottom bar as before. `web_app/e2e/story-nav.check.mjs` checks this at 1440×900 (run it against a running app: `node e2e/story-nav.check.mjs --base http://localhost:5173`). These keys also move: PageDown, Space, down arrow and right arrow go on (on a topic story a sideways swipe does too, #1224); PageUp, Shift+Space, up arrow and left arrow go back; Home and End jump to the first and last screen. They do nothing while focus is in a field, a select, a table or a figure that scrolls on its own. Touch scrolling is never taken over (see "How the screens move" for the wheel). The address follows the screen in view (`?screen=sites`, replacing the entry), so a shared link opens on it.

### Running the story nav and scroll checks (#1722)

Run both by hand from `web_app/`, with the app on 5173 and the API on 8001 (they read real story data; nothing is stored):

```bash
cd web_app
node e2e/story-nav.check.mjs      # 1440x900: Next and Back stay put on every screen of /stories/data-centers, national and ?state=AL
node e2e/story-scroll.check.mjs   # Pixel 7: scrolling a long screen or a drill sheet never changes ?screen=; place changes land on Overview
```

Both take `--base <app address>`. Fixed 11 Dec 2026 (#1722): they had fallen behind the story, and the app was right. `story-nav` still clicked Next on a cover that #1282 removed, so it waited for a first screen that was already behind it; it now counts Overview as screen 1, and presses a key again only while the live screen has not moved (a key sent as a screen settles is dropped). `story-scroll` used `/stories/guns`, a topic that is not published, and expected a long scroller on a phone screen that `useScreenFit` now fits to the window: the long scroller exists once "More on this screen" is open, so it opens that first (the same for the number a drill sheet opens from); and the Overview map's "Show one state" menu is gone, so Alabama is picked in the headline's place dialog. The long-screen check uses `/stories/traffic-safety`; pass `--long` if that topic is ever unpublished.

CI: these cannot run in CI today. They need a running app and API with warehouse story data (meeting counts, positions, topics), and CI has no such fixture, so like the other `e2e/*.check.mjs` checks they stay a by-hand check before changing story navigation or scrolling. Running them in CI would take a small committed data fixture served by a test API, which is not planned yet.

### The place in scope

The page reads `?state=AL&city=Tuscaloosa` (a city only with a state). The sentence blank already names the place (**the United States**, a state, or a city). Under a state or city the bar also says **Showing:** that place, with one-click **All of [state]** and **National only**; under the United States it does not repeat **Showing: National** (#959). The label, the queries and the charts change together, and the place is carried to the hub and to every link at the end of the story. A screen with nothing in scope says "No data available for this place." and offers to show the state or the national data. Data center sites have no city in their source, so with a city chosen the sites screen shows the state and says so in its sentence and caption.

### The voice

Headlines and context lines come from pure functions in `web_app/src/utils/dataStory.ts`, tested in `dataStory.test.ts`.

- Use counts, rankings, shares, contrasts and change over time. Name the scope in the sentence.
- A share or a ranking is stated only from whole-scope counts the endpoint returned. A list that is capped says "most recent N" and never gives a share or a trend.
- A sentence that ends in a question leads to the next screen only when the next screen answers it.
- No sentence describes how the page is built ("one screen at a time", "each dot opens its source"). The reader gets what the record says and what comes next. The source of a "For context" screen stays on its card.
- No causes ("because", "due to", "driven by"), no forecasts, no judgments (good, bad, worrying, best, worst, should, problem, crisis) and no claim about what people in general think. The one exception is the story's question itself, which asks "Should ...?" and is not a finding. The records are meeting records, not a survey, and a concern count is a count of passages, not of people.
- A header never starts with a number, so a sentence that would start with a count starts with a word ("Of 26 data center sites in Alabama, 14 are operating, ...").
- Missing data gives a neutral description of the chart, never a filled-in number.

### Colours

The hub, the story and the challenge use the CommunityOne Navigator house theme from `web_app/src/utils/folioThemes.ts` (the one the Data explorer Matrix map defaults to), applied as custom properties on the page wrapper through `web_app/src/utils/houseTheme.ts`. The challenge's reveal bars are Agree in the teal accent, Disagree in amber and Not sure in neutral, each with a text label and count so colour is never the only cue. Teal, red and plum (and their lighter tints) mean only a stance: Spoke for, Spoke against, Spoke, no side. A chart of speakers draws each stance in its map colour whatever its rank (`stanceGroupColor` in `storyColors.ts`), and every other chart takes its groups from `GROUP_COLORS` in `houseTheme.ts`: navy, amber, blue, ochre, light blue, slate, with a warm grey as the seventh concern. A group's colour is picked in one order (`groupColor` in `utils/groupColor.ts`): its stance, then its site status, then its rank. "Spoke, no side" is plum everywhere, and "Asked a question", where a chart lists it on its own, is a lighter tint of that plum. In tone charts (outcomes and sides) against and denied are the map's red, moratorium is amber, and mixed is plum. A site's status has one colour and one word on every screen (`SITE_STATUS_COLORS` in `screenBoxes.ts`): Operating navy, Under construction amber, Planned blue, Cancelled and the unlisted statuses grey. A unit test fails when one of these palettes holds a stance colour.

## What a chart shows

The charts are the challenge's (`ChartPanel`). The listed-record charts (meeting passages, agendas, decisions, jobs claims) are drawn as a unit matrix of squares (#1140, see the Meetings screen above); the others are dot charts, and one dot is one real record: a speaker, a meeting, an agenda, a site, a project, a jobs claim, a mention of a concern. Dots are grouped under a heading with the group's real count and share. They appear one after another when their screen arrives. Each chart has a FIG. caption with source and scope, an honest note when the list is capped, and **Show data table**. A long figure scrolls inside its own frame so the headline stays in view.

There are two kinds of dot chart, and the caption says which:

- **Listed records** (sites, projects, jobs claims, meeting passages, agendas, company-hosted meetings). The endpoint returns the records, up to 500, and each dot opens its source. When the endpoint also counts the whole scope, the heading states that count and its share and says how many are drawn ("Operating · 118 records · 60% · showing 24"). When it does not count per group (projects by status), the heading says only how many are drawn ("Planned · 5 shown") and gives no share. A share is never worked out from a capped list.
- **Counts** (who spoke up, concerns, meetings in the opener). The endpoint returns totals, not records. Up to 240 the chart draws one dot per record. Above that one dot stands for 2, 5, 10, 20, 50... records, the smallest that fits, and the caption says so ("Each dot is 10 meetings; the last dot of a group is what is left over."). The last dot of a group stands for the remainder and is drawn smaller, so the dots always add up to the real count. The arithmetic is `dotRatio` and `countDots` in `web_app/src/utils/stanceGame.ts`, with tests.

### Meetings screen: trend line, milestone track and period dumbbell (#1140)

The Meetings screen (chart `meeting-mentions`) opens with three figures, all for the place in scope:

- **Trend line.** Distinct meetings per year whose transcript discussed the topic, with the quoted passages in the tooltip. A toggle switches to the topic's **share of recorded meetings**: meetings on the topic divided by every recorded (transcribed) meeting in the same place and year (`recorded_meeting_year`). The line carries the note "Meetings in our record by year; recording coverage grew sharply in 2025–26, so the rise partly reflects coverage." A year with nothing recorded, or with no meetings on the topic and fewer than 25 recorded meetings, is a gap in the line, never a zero; the note names the gap years. A year with far fewer recorded meetings than the years around it and than the place's typical year (nationally, 2024: 932 recorded against about 13,000 a year around it) is **thin** ([#1207](https://github.com/getcommunityone/open-navigator/issues/1207)): its count is a hole in our recordings, not a drop. On the count line it is a hollow point on a dashed line and the note says "Only 932 meetings were recorded in 2024, so that year's count is not comparable." When a year is thin the chart opens on the share of recorded meetings, which is still comparable, and the Meetings toggle stays available. The year axis prints only the labels that fit the chart's width: the first and last year always, and in between every year, every 2nd, every 5th or every 10th, whichever is the smallest step that keeps the labels apart. On a phone, 2016–2026 reads 2016, 2018 … 2026. Labels are never rotated. The period dumbbell's % axis follows the same rule ([#1222](https://github.com/getcommunityone/open-navigator/issues/1222), `web_app/src/utils/axisTicks.ts`).
- **Milestone track.** Under the line, on the same year scale, one lane per kind of event: meetings where officials approved, denied, tabled or adopted a moratorium (an **AI reading** of the transcript, labelled as such on the card), and state bills enacted once `topic_legislation_bill` is served. Click a square, or select one and use the arrow keys, Home and End; the card below gives the date, place, what happened and a link to the meeting or bill. Under 560px wide the track becomes a tap list, newest first.
- **Period dumbbell.** Last year (hollow circle) against this year (filled dot) for each state in national scope, or each town in state scope, with a ±pp label and sort buttons (by this year, by change, by last year). Rows with too few recorded meetings are left out and the note says how many. **Moved earlier (26 Nov 2026, owner: "earlier in every story", [#1192](https://github.com/getcommunityone/open-navigator/issues/1192)):** in the Data Center Story it is now on the **Overview** screen, the first screen after the cover, right under the overview map (the dot map, or the state's county map), and it is no longer drawn on the Meetings screen, so it shows once. In a city scope the Overview says the comparison is drawn by state or by town within a state and points to **All of [state]**, instead of drawing nothing. The chart never disappears silently: while loading it says so, a failed request says "could not be loaded right now", and a scope with no per-year counts of recorded meetings (`recorded_meeting_year` not loaded, [#1194](https://github.com/getcommunityone/open-navigator/issues/1194)) or no rows at all reads "No comparison to draw for [scope] yet: either no meetings on the topic are on record for [year] or [year], or the yearly counts of recorded meetings per state have not been loaded."

Every other topic story (`/stories/<topic>`, for example `/stories/water-fluoridation`) shows the same trend line, milestone track and period dumbbell under its map, in a **Meetings over time** section that follows the page's state filter. That section sits directly under the state map, above the companies, meetings and decisions lists, so it is the second thing a reader sees (checked for #1192; it already sat there). Topics other than data centers count meetings from `topic_transcript_link` (no passage counts) and read their milestones from `topic_meeting_lean`.

Below them, the passages are a **unit matrix**: one square per passage, regrouped by a toggle (All, By year, By state or By town, By outcome, By who spoke). The outcome and public-lean groupings are an AI reading and say so. The decisions, agenda and jobs-claim charts use the same matrix with their own grouping first. The design and thresholds: [Story charts: timeline, dumbbell and unit matrix](../development/story-charts-timeline-dumbbell.md).

**Where a square is drawn ([#1727](https://github.com/getcommunityone/open-navigator/issues/1727)).** Each square is placed
by a percentage of its own box (`transform-box: fill-box`), never by a CSS pixel length. The phone layout shrinks a figure
with CSS zoom, and Safari's engine applied that zoom to pixel offsets as well as to the chart's box, so in that engine the
squares landed on each other on a phone: Oregon's 37 operating sites were one solid block (measured with phone profiles
in Playwright's WebKit build, not on an iPhone). A percentage is not a length, so every
engine draws the same grid, and the squares still slide when the grouping changes. `web_app/e2e/matrix-squares.check.mjs`
checks that no two squares overlap, on two phone profiles and a desktop, in Chromium, Firefox or WebKit (`--browser`). It
is run by hand, like the other e2e checks.

The headline names the year with the most meetings when the passage list is complete ("Data centers came up in 71 meetings in Texas, most of them in 2026 (278 quoted passages)."); when years tie or the list is capped it keeps the plain count.

### State bills, votes and the five positions (#1274)

Every topic story (`/stories/<topic>`) has two screens after **Who spoke**, and the Who spoke screen gains a chart for topics read with five positions. All three come from our own records and follow the page's state filter:

- **State bills** screen. A US map with each state coloured by the furthest any of its bills on the topic got: enacted, passed one chamber, introduced and pending, or failed. The bills are our copy of OpenStates, matched by the topic's keywords in each bill's subject tags, title and abstract. Two filters recolour it: the period (the last two years with bills, or every year) and the direction (for water fluoridation: ban, restriction, protection, study, or direction not stated). Click or tap a state, or Tab to it and press Enter, to list its bills, each linked to its OpenStates page; every state with a bill is also listed under the map. A bill whose title and abstract don't say which way it goes is shown by status only, never guessed.
- **Who spoke** screen, five positions. For a topic whose meeting reading has five positions (water fluoridation), one bar per position, counting meetings whose AI reading (Jev) put the public who spoke closest to it. Water fluoridation's five: Support, require everywhere · Support, each community decides · No opinion · Oppose, each community decides · Oppose, ban everywhere. It counts meetings, not people; meetings where the public didn't speak are given in the note. Other topics keep only the four-way breakdown.
- **Votes** screen. Meetings where, in the AI reading, the council or board voted to move the topic forward (fluoridation: keep or start it), voted to stop or limit it (end it), or tabled or put it off: totals that double as filters, a column per year, the states with most actions, and the meetings themselves, each linked to its recording with how sure the reading was.

There is no ballot-measure chart: we have no ballot-measure data on these topics yet ([#1275](https://github.com/getcommunityone/open-navigator/issues/1275)). Rules, colours and counts: [Topic legislation map, positions and local actions](../development/topic-legislation-map.md).

### Coming up, and the home page's What happens next strip (#1302)

Owner, 27 Nov 2026: upcoming meetings and legislation are "where we have the greatest impact". Every story (the topic stories and the Data Center Story) has a **Coming up** screen second, right after Overview, and it always stays in the story:

- **What, when, where, how to take part.** Each scheduled meeting or public hearing shows its date, the place, the title, why it is listed (the agenda names the topic; an official notice lists it; or "Agenda not posted yet. Gwinnett County discussed data centers on Jun 15, 2026:"), the quoted evidence with the topic's words marked, and a link: the agenda, the meeting page, the livestream or the official notice.
- **State bills still open**, dated by their last action and linked to OpenStates, furthest along first.
- **Nothing upcoming.** The screen says "Nothing upcoming on record for Georgia." and links one level up (a city to its state, a state to national) with that level's count. No stand-in items.
- **Home page.** Under the story card and its map, a strip of cards for the story and place in the URL (`?topic=` / `?story=`, `?state=`, `?city=`): **Coming up** first and highlighted, then **Meetings** and **State bills**. Each is one real number and one line and opens that screen of the story at the same place. It scrolls sideways on a phone.

- **Nonprofit events (#1347).** Events a nonprofit tied to the topic (by a meeting, its mission or its name) publishes on its own website, read from schema.org Event markup or an iCal feed, show as **Nonprofit event** with "Hosted by &lt;org&gt;" (a link to its page), the host's own evidence, and a link to the host's event page. Sources, terms and counts: [Upcoming events of nonprofits](../development/organization-events.md).

- **Nonprofit events (#1347).** Events a nonprofit tied to the topic (by a meeting, its mission or its name) publishes on its own website, read from schema.org Event markup or an iCal feed, show as **Nonprofit event** with "Hosted by &lt;org&gt;" (a link to its page), the host's own evidence, and a link to the host's event page. Sources, terms and counts: [Upcoming events of nonprofits](../development/organization-events.md).

How items are found, what the warehouse holds and what is left out: [What's coming up on a topic](../development/topic-upcoming.md).

### Who's working on this: the Nonprofits screen (#1346)

Every topic story and the Data Center Story has a **Nonprofits** screen right after Coming up, and it always stays.
It lists the nonprofits in the scope tied to the topic by the record, strongest evidence first: named in one of the
topic's meetings, then a 990 mission that names it, then its name, then its IRS category. Each shows its name (a link to
its organization page), city, latest revenue with the tax year when we have one, a one-line mission, why it is listed
and the quoted evidence with the words marked (and "Watch that meeting" for a meeting mention), its website when we have
one, and a side only when its own name or mission states it. Three are listed first so they fit a phone; "Show all"
opens the rest. The counts by evidence follow the shared display rule (`pickDisplay`): a sentence for a few, bars for
more. An empty scope says "No nonprofits on record for Georgia." and links one level up with that level's count. Data
and rules: [How organizations are tied to topics](../development/topic-organizations.md).
### Who's working on this: nonprofits on a topic (#1345)

The nonprofits tied to a topic come from `public.topic_organization` (one row per topic × organization) and
`GET /api/topics/{topic}/organizations?state=&city=`. Each is tied by the record, strongest first: **named in one of the
topic's recorded meetings** in its state, word for word and near the topic's words; its **990 mission** names the topic;
its **name** does; or its **IRS (NTEE) category** is the topic's field. The API ranks them that way, then by latest
revenue, and gives each one's evidence (the meeting passage or mission with the words marked), city, mission, latest
990 or IRS revenue with its tax year, and a side only where the organization's own name or mission states one. How the
rules were chosen and checked: [How organizations are tied to topics](../development/topic-organizations.md).

### What happened next: the chain from meeting to outcome (#1314)

A **What happened** screen follows Coming up on every story. It walks from the meetings where the topic came up to what followed, one step at a time: **Meetings** → **The public** (meetings where the public spoke, mostly opposed / split / mostly supportive) → **Officials** (meetings where the council or board moved it forward, stopped or limited it, put a moratorium on it, or tabled it) → **State bills** (by status) → **Named a bill** (meetings that wrote one of the topic's state bills by number) → **What's next** (meetings and hearings ahead, bills still open). Each step is one count, a line in words and up to three linked examples. **See all** opens that step's screen. An empty step says "No recorded … yet". The flow runs top to bottom on a phone and left to right on a wide screen. The home strip gains a **Votes** card. How meetings are tied to bills: [How meetings are linked to state bills](../development/meeting-bill-links.md).

**The Meetings figure is the map's count ([#2644](https://github.com/getcommunityone/open-navigator/issues/2644)).** The headline and the Meetings step use caption facts `meetings` for the place in scope, the same figure as the map and the Meetings screen. They do not use `steps.meetings` from `GET /api/topics/{topic}/outcomes`, which counts the same meetings but can be older, because it is built ahead of time in `topic_outcome_count`. While the caption facts are still loading, the chain does not draw a meeting count. If those facts fail or have no figure, the headline states no number. The other steps stay on the outcomes response. When the two meeting figures differ, the note under the chain says an example can be a meeting the map does not count. The story does not show `GET /api/topics/{id}/meetings` `total`. The wider mention set, when it is shown, stays in the passages line that names it ("meetings whose records mention data centers"). Since [#3012](https://github.com/getcommunityone/open-navigator/issues/3012), a data-center meeting count on the story and the home map says it is a term match: "[Place] has N meetings whose records mention data centers". The ⓘ says a meeting counts when its records mention data centers, including a city's own server room or a software contract. Caption facts, the map and the outcomes chain all count `topic_meeting_year` (23 December 2026, [#5103](https://github.com/getcommunityone/open-navigator/issues/5103)). That replaces the 19 December choice to show the larger mention count ([#4750](https://github.com/getcommunityone/open-navigator/issues/4750)).

## Add a story

1. Add the screens to `web_app/src/utils/dataStory.ts` (a list like `DATA_CENTER_STORY`: an `id`, a short word, the dataset key and the kind; start with a `question` and a `scope` screen and end with a `verdict` screen) and a function per record screen that returns its headline and context from the endpoint's response. Add them to `screenText` and cover them in `dataStory.test.ts`, including the empty and failed cases and the banned wording.
2. If the story needs a dataset the charts do not have yet, add it to `chartSpec` in `web_app/src/utils/stanceGame.ts` and to `fetchChartData` in `web_app/src/api/stance.ts`, with its test.
3. Register the story in `STORIES` in `web_app/src/pages/DataStory.tsx` and add its card to the hub in `web_app/src/pages/DataStories.tsx`.
4. Add the pack (`api/stance_packs/<pack>.json`) with the story's `question` and its statements. Give each statement the story screen that asks it (`story_screen`) and, only when agreeing clearly lines up with one side of the meeting speakers, `speaker_lean` (`for` / `against`); see [Story statements and where you sit](../development/story-statements-where-you-sit.md).
5. Update this page.

## Moving to the next screen

When you stop on a screen that has a next step, the page draws your eye to it. After about six seconds with no scroll, tap or key, the main button gets a small cue: its arrow slides a few pixels and back and a light passes across it. If the button is not on screen, the bar at the bottom of the window is showing it, and the cue plays there. On a phone the story's own bottom bar (#1102) always shows **Next**, so the cue is not drawn on a phone story. This is the same on the hub (**Start**), in the story (**Next →**) and in the challenge.

- The cue repeats about every eight seconds, at most three times, then it rests.
- Anything you do (scroll, tap, type) starts the wait and the count again. So does arriving on a new screen, and there the wait begins only after the screen has finished arriving.
- It never plays while the place picker is open, while a data table is open, while you are typing in a field or selecting text, or while the tab is in the background.
- It is never shown on a group of answers: no answer is pushed.
- Focus does not move, nothing is announced to a screen reader, no control is added and nothing shifts.
- With reduced motion nothing moves: an outline inside the button shows and goes, once per cue.
- The hub cue is visual only. On the story, with **Play sound in stories** on (Settings, Site tab, or the site menu; off by default, #1319), the first idle nudge also plays one soft page-turn cue, and advancing to a new screen plays the same soft cue (after your first click or key unlocks Web Audio). Answering still plays the lock cue. The challenge is louder: its arrow hops twice and the light is brighter, and its first idle cue plays a soft sound when sound is on (#966).

| Timing | Value | Constant |
| --- | --- | --- |
| Stillness before the first cue | 6 seconds | `NUDGE_IDLE_MS` |
| Between cues | 8 seconds | `NUDGE_REPEAT_MS` |
| Cues before it rests | 3 | `NUDGE_MAX` |
| One cue | 1.4 seconds | `NUDGE_CYCLE_MS` |
| A screen's arrival, before the wait starts | 1.2 seconds | `NUDGE_ENTRANCE_MS` |

The timing is a pure function, `shouldNudge` in `web_app/src/utils/idleNudge.ts`, with tests. The hook that runs it is `web_app/src/hooks/useIdleNudge.ts`: it adds the class `is-nudging` to the button or the bar for one cue, and `stance.css` draws it. This replaced the story's separate "Scroll" / "Swipe up" cue, so there is one cue at a time. (The Data explorer's Matrix page still uses that older cue, `ScrollCue.tsx`; it has no floating bar.)

## Wording: "mixed", "both sides spoke" and "divided" ([#1381](https://github.com/getcommunityone/open-navigator/issues/1381))

The numbers on the maps and captions count **meetings**, not comments. Each meeting is read once (`topic_meeting_lean`) for how the public leaned at it. Three words are kept apart:

- **Both sides spoke** (legends, chips) or **mixed** (running text): at that meeting the public spoke on both sides. It is not neutral. The API value stays `lean='split'` / `public_stance: 'split'`.
- **Spoke, no side**: the public spoke without taking a side (a separate "no opinion" position on some topics). Never merged with "both sides spoke".
- **Divided**: the headline for a place where no side has more than half of the meetings where the public spoke ("Ohio is divided on gun control."), the same word used for officials' votes.

Counts say what they count: "Of 7,036 meetings read nationwide, the public spoke on gun control in 438 (197 favor gun limits, 97 favor gun rights, both sides spoke at 144)." Only counts from the caption comment data (`meeting_comment`) are called "comments".

"Both sides spoke" is a meeting-grain label only: several people at one meeting disagreed. A single comment or speaker is one person and is never labelled "both sides", "mixed" or "split". A per-comment or per-speaker reading that comes back mixed (for example one segment that merged two speakers) is shown as "Unclear (may be more than one speaker)". Today no per-comment display shows a mixed value: the speaker counts use "Spoke, no side", and "both sides" appears only on meeting readings, worded "At this meeting: both sides spoke" under a quote.

## Unified box charts and cross-page particle flights ([#1400](https://github.com/getcommunityone/open-navigator/issues/1400))

Across home, maps, and story screens, data units share the `[data-box]` square geometry inspired by the `vizjb12` interactive patterns:

- **Box maps everywhere.** State box maps (`StoryStatesMap`), Overview national dot maps (`StoryDotMap`), and state county maps (`StoryCountyMap`) render their data units as rounded `<rect data-box="">` squares (while town and city pin markers on county maps remain `.stance-map-place` rings). `MapDrill` animates national↔state drills as flying rounded boxes and yields automatically when a cross-page particle flight is already active.
- **Unit matrix and category spotlighting.** `ChartPanel` (for `meeting-mentions`, `agenda-items`, `decisions`, `job-claims`, `sites`, `projects`, `community-events`, and `positions`) and `PositionsBlock` render `UnitMatrixChart` when 6–400 real individual records are present (`!spec.countsOnly`), tagging each square with `data-box` and `data-group`. Hovering, clicking, or pressing Enter/Space on any group heading spotlights that group's squares and dims all others to `--neutral-data`.
- **Sorted bars, not a grid of squares ([#1770](https://github.com/getcommunityone/open-navigator/issues/1770)).** A count split into groups (`FitDisplay` bars, `NonprofitsPanel`, `TopicPositionsBreakdown`) is drawn as sorted horizontal bars, largest first, each with its name, its count and its share of the bars drawn ("Traffic 76 · 44%"; a share that rounds to 0 reads "under 1%"). A stance keeps its own colour. The grid of 100 squares (`BoxWaffleChart`) is gone: the owner found it very hard to read (December 4, 2026), and the reader had to count squares or match colours to a key. Every bars screen has the small strip of boxes at the top, which the screen-to-screen flight lands on.
- **Cross-page and cross-screen particle flights** (flights to and from the home page removed in [#1550](https://github.com/getcommunityone/open-navigator/issues/1550); flights between story screens remain). `BoxFlightProvider` wraps the router in `App.tsx`, snapshotting outgoing `[data-box]` elements on navigation between `/` and `/stories/:storyId` (`HomeDataStories`, `HomeTopicStoryCard`, `HomeOutcomesScroller`, `StoryClose`, and story **Done** / topic-dropdown switches), gently lifting/holding starting boxes while waiting up to `2200ms` for the destination `[data-box]` grid to settle, and flying particles (straight lines, see [#1485](https://github.com/getcommunityone/open-navigator/issues/1485) below) across a fixed `pointer-events: none; aria-hidden="true"` viewport canvas. `useStoryBoxTransition` runs the same particle flight when stepping between screens inside `DataStory` and `TopicStory`, and home topic pill switches (`HomeDataStories`) use `document.startViewTransition` when supported. Under `prefers-reduced-motion: reduce` a flight is a cross-fade only (the new boxes fade in, no canvas).

## Hot and trending topic pills, and the flight on a switch ([#1416](https://github.com/getcommunityone/open-navigator/issues/1416))

**The row's order is fixed ([#1800](https://github.com/getcommunityone/open-navigator/issues/1800)).** The header's row of topic chips starts with Data centers, the site's lead story, then lists every topic by its meetings nationally in the latest year (2026 so far), most first; on December 4, 2026 that was Property ownership (3,537), Police matters (3,303), Homelessness and shelters (2,543). Every topic is ranked, not only the ones rising or heated (`allTopicPills`). The order and the topics are the same on every page and for every place: picking a state or a town does not reshuffle the row (the owner, December 4, 2026: "This order changing is confusing"). Before, the row was ranked for the chosen place by how fast each topic was rising, so it changed on every drill-down. The rules are `pinFirst` and `rankByMeetings` in `web_app/src/utils/hotTopics.ts`, used by `SiteHeader.tsx`; the home hero's picker and Browse all topics keep their own ranking.

The home hero’s headline picker includes live stories and topics that are hot or trending for the page’s place. It is built in the browser (`web_app/src/utils/hotTopics.ts`) from the catalog's live stories and one `GET /api/topics/yoy?state=&city=` response (the same one Browse all topics reads, so there is no new endpoint):

- **Live stories**: always in the picker.
- **Rising** (▲): the top 8 topics the API marks `comparable` whose share of recorded meetings grew by at least 25% on last year (minimum meeting counts are the endpoint's own).
- **Heated** (🔥): the top 6 topics with a `heat_mean` of 3 or more; the API only returns it with at least `min_heat_rated` (20) classifier-rated public speakers.
- **Order**: rise score (change capped at +300%) plus heat score ((mean − 1) / 4), highest first; ties go to live stories, then to more meetings this year. The order is recomputed for each `?state=&city=`.
- **State hero layout** (#1498): at state scope the card stretches so the Start CTA sits at the foot of a taller state map (Alabama and other tall states no longer leave a dead empty band under the lede).

Choosing a topic without a story swaps the hero to its meeting view (`HomeCandidateTopicCard`): the headline comes from the yoy counts for the place, the map is the topic's own meetings (county map at state scope, state map nationally), and the one action opens its meetings in Browse topics. Where nothing was recorded the headline says so. Every topic carries `?topic=<slug>`.

> **Superseded on the home page by [#1550](https://github.com/getcommunityone/open-navigator/issues/1550):** the home hero no longer runs a particle flight. The paragraph below records the #1416 behaviour.

Switching topics from the headline picker prefetches the new topic’s data before the swap, then flies the hero map's boxes into the new layout with the #1400 particle flight; a newer pick supersedes an older one. A place change into a state uses the same flight. Returning to National reveals the complete grid in place so no dots travel through unrelated states. With reduced motion the map and card crossfade. `e2e/hero-topic-switch.check.mjs` checks the headline picker, switching and place flights at Pixel 7 and 1440 for national, GA and FL.

## Box flight lands on the settled boxes ([#1485](https://github.com/getcommunityone/open-navigator/issues/1485))

Owner feedback (phone): the flight "ends at a spot below its intended place and jumps". The flight was planned from one read of the target boxes, taken as soon as their count had been the same for two frames, so the canvas landed on a rect from before the screen's fit zoom, scroll landing, fonts and box mounting had finished (errors of 40 to 270 px on a 412 px phone).

- **Settle, then plan.** The flight waits until the destination's box count has held for 110 ms (it gives up waiting after 1.7 s). It does not wait for the headline or the fit to stop moving the rects: those keep changing for more than a second, and waiting held the old boxes still. The flight's clock starts when the plan is ready, and each frame retargets onto the live rects. A slow measure does not eat the move, so the boxes still travel the whole way.
- **Land on the live box.** Every destination pose keeps a reference to its DOM box (`ParticleBox.el`) and `retargetPlan` re-reads its rect each frame, so the flight ends exactly on the rects the DOM boxes have. Then the canvas fades out while the real boxes fade in from transparent over 220 ms on the same rects (`box-flight-in` on `[data-box-flight-reveal]`). The map's own arrival fade is suppressed for that handoff, so the end does not flash.
- **Motion from vizjb12.** Straight lines, no tilt or arc, `cubic-bezier(0.7, 0, 0.2, 1)` for position, size and colour, 640 ms per box plus a delay of up to 260 ms by reading-order position (about 900 ms in all). Opacity uses the quicker ease-out. Size moves with position for the whole flight and is the landing size only as the box arrives. Boxes keep identity: within a group they pair in reading order. Screens that do not share a group (Nonprofits → What happened) pair by colour instead, so a teal box lands on a teal box and that colour travels as one flock. The What happened chain uses the same swatches as the nonprofit boxes. The flight carries every box on the map (a state map is 2,240, a zoomed one 4,188; the cap is 4,500), so the landing does not add or remove boxes the move never showed. While a flight is hiding the map, the grid mounts in one slice instead of 400 boxes at a time. When the destination truly has more boxes, the extras split from a box of the same colour that is already flying. When it truly has fewer, a surplus box flies into a landing of its own colour and fades as it joins that flock.
- **Home place toggle.** The header's National / place control and a title place pick do not remount the home page. A move into a state snapshots the hero’s boxes before flight. A return to National warms the country outlines while the state is selected, then reveals the complete map as soon as its grid is ready. Other pages still remount, so a page that reads its scope once on mount follows the new place.
- **No black boxes.** An HTML box's computed `fill` is black; the colour now comes from `fill` only on SVG marks and from the background otherwise.
- **Check.** `web_app/e2e/box-flight-landing.check.mjs` (with `window.__boxFlightProbe`) compares each flight's final canvas rects with the settled DOM rects on every screen at 412x915 and 1440x900, tolerance 1 px; `--frames dir` saves a screenshot sequence through the first transition.
- A screen with no countable records shows one empty-state box (group `none`), never invented boxes.

## Home hero: state zoom instead of particle flights ([#1550](https://github.com/getcommunityone/open-navigator/issues/1550))

Owner feedback (2026-11-29): the home page had become slow to load, and its particle flight did not work. The home hero no longer runs any box (particle) flight:

- **Removed.** `HomeDataStories` no longer snapshots the map's `[data-box]` rects. It used to do so at 900 ms and 2.2 s after load, after every scroll or resize, and before every place pick, through the retired `HERO_PLACE_FLIGHT` event. The topic switch, place changes, **Start**, county drill-downs and a state click (`StoryStatesMap`, `HomeTopicStoryCard`, `HomeOutcomesScroller`) no longer launch a flight. A story's **Close** and **Done** no longer fly boxes back to `.home-story-map`. Flights between screens inside a story (`useStoryBoxTransition`, `MapDrill`) are unchanged.
- **Topic switch.** The new topic's data is prefetched, for up to 1.5 s, then the card swaps with its own short fade. The hero map itself stays mounted (#1458): one map slot stays on the card across data centers, a topic story and a candidate topic, the country squares recolour in place, and a drilled state's shapes do the same, so a topic pick does not remount thousands of boxes. Returning from a state to the country keeps those squares parked and hidden rather than drawing them again.
- **Place change: the Data Explorer's zoom.** The national box map and a state's county map share one coordinate space, the us-atlas Albers 975×610 projection. So a place change is a camera flight of the new map's `viewBox`, starting from the old map's frame. It mirrors the Data Explorer drill-down (`CensusDrilldownStage`): d3 `interpolateZoom`, cubic in-out, 900 ms.
  - **National → state:** the state map starts framed on the whole country, with the state small at its place in that frame, and flies in.
  - **State → National:** the national map starts framed on the state and pulls back to the country.
  - **State → state, or a city in the state:** crossfades.

  The zoom waits until the new map has mounted every box (`data-grid-complete`) and keeps it hidden until then (`data-hero-zoom-pending`, at most 3 s), so it never plays against a half-drawn grid. The SVG clips to its own box, so nothing spills over the headline. Only one attribute changes per frame. With **prefers-reduced-motion**, or when no previous frame is known, the map crossfades instead (`data-xfade`). Code: `web_app/src/utils/heroZoom.ts` (tested in `heroZoom.test.ts`) and `web_app/src/components/home/useHeroStateZoom.ts`.
- **Check.** `web_app/e2e/hero-topic-switch.check.mjs` now expects zoom frames (`svg[data-hero-zoom]`) and no particle canvas on National ↔ Florida.

## Story Overview national map uses the home page's stance split ([#1554](https://github.com/getcommunityone/open-navigator/issues/1554))

The Data Center story's national Overview map (`StoryDotMap`) used to shade every state by meeting count in one teal ramp. The home page's national map splits each state by speakers' recorded sides, so the same National view meant different things on the two pages. The owner saw an "all green national" after leaving a coloured state drill-down.

The story map now takes the same speakers-by-state data as the home map (`/api/data-centers/positions`, `by_state`, through the same cached query). A state with speakers on record is banded left to right by its real counts: against, for, spoke with no side. States without speakers are grey by meeting count, darker for more. The legend and the hover line name the sides. The "All states" picker and the in-page state pick are unchanged. Without stance data the map falls back to the teal meeting ramp.

## One quick, straight drill zoom everywhere ([#1552](https://github.com/getcommunityone/open-navigator/issues/1552))

Owner feedback (2026-11-29): the #1550 zoom swirled (d3 `interpolateZoom` pulls back before it pushes in) and was slow (900 ms). Drill-downs also behaved differently on different pages: the story Overview still played the #1195 box morph, and a county click had no motion at all. All map drills now use one straight camera move. The size changes evenly and the centre moves with it, so the target grows in place without swinging. The motion eases out (fast start, soft landing).

- **On a click, the map already on screen zooms, then the page switches** (`utils/heroZoom.ts`: `drillThen`, `zoomTo`, `groupFrame`, 380 ms). It does not wait for the next map's data, so the drill feels instant however long the next map takes to load.
  - **Story Overview** (`MapDrill`): picking a state zooms the national map into that state, then the scope changes. **United States** zooms the state's county map out to the country frame, then switches. The #1195 canvas box morph is gone.
  - **Home and topic-story national map** (`StoryStatesMap`): clicking a state zooms into it, then opens its story.
  - **County maps** (`StoryCountyMap`): clicking a county or a town ring zooms into that county, framed from its boxes (`data-group` on each `MapBox`), then opens it.
- **Home hero place change** (National ↔ state from the place control, `useHeroStateZoom` → `components/stance/useMapZoom.ts`): the new map's viewBox flies from the old map's frame along the same straight path, in 450 ms. State → state crossfades.
- With **prefers-reduced-motion**, nothing zooms; the switch happens at once.

## The story fetches once, at the level it speaks for ([#1564](https://github.com/getcommunityone/open-navigator/issues/1564))

Owner report: clicking Tallahassee on the home Florida map left the story's map blank for a long time. The story started every screen's queries (about 20) for the town while `useStoryScope` was still deciding the level. A town with few meetings then stepped up to its state, and every query ran again. Measured locally, the county map drew 5.3–5.8 s after the click.

- `useStoryScope` now returns `settled`: true once the place's caption facts (and, for a city, its county inputs) have loaded. The Data Center story renders one map placeholder until then and only then mounts the story, so each query runs once, at the settled level. The #1285 step-up and its note are unchanged.
- A county or town click on the home map calls `prefetchStoryScope` at the click (`StoryCountyMap` `onDrillStart`), so the check runs during the drill zoom and is usually ready when the story opens.
- Same measurement after the change: the map drew at 2.9–3.4 s, with no town-scoped story requests. Most of the remaining time is rendering the story's screens in dev mode.

Topic stories also wait for the effective state or national scope before fetching their screens ([#1578](https://github.com/getcommunityone/open-navigator/issues/1578)). The first load shows a map placeholder. A later place change keeps the current story visible until the new scope is resolved. Clicking a county or town on the home topic map starts the state scope lookup during the zoom.


## Story tile flight boundaries

Story tile flights run when both screens have at least five visible tiles below the black header divider. The straight-line flight starts once the destination tiles are ready. The canvas stays below the divider and clips around the active screen’s heading and lead text so they remain readable.

## One number per count (#1705)

Each count has one unit and one number wherever it is printed.

- **Lead count.** The row of large counts shows nothing until the meetings response has loaded, so the next count (agendas) never leads for a moment. A count that loaded as zero is left out.
- **Passages.** `counts.passages` is the total on record; the list holds at most 500 rows. When fewer rows are loaded than the total, the Meetings screen says "showing the newest 500 of 6,323 meeting passages", never the cap as the count on record.
- **Meetings.** The national map's title uses the full `counts.meetings`; when the by-state sum is lower, the caption says how many meetings are not placed in a state (the difference, only above 0). The position basis says "Of 1,828 meetings read so far (of 1,859 where it came up) nationwide, …" when the meetings the classifier read differ from the meetings where the topic came up, and keeps "Of N meetings read" when they are equal.
- **Votes.** Ballots read "Votes cast: 79 for and 10 against, in 12 decisions"; decisions read "decisions: 7 went for, 5 against". The bare words "recorded votes" are not used for both.
- **Sites.** At the Over time strip's resting year (the latest real year, where the screen opens) each site's served `status` sets its phase, so the strip and map equal the Sites screen counts. The other years follow one rule (`phaseInYear`, `web_app/src/utils/siteTimeline.ts`), so a site never steps backwards from one year to the next: before the resting year it is never shown further along than its status today; after it, it moves on only at a dated step that is still ahead; a cancelled or no-longer-listed site stays so. A site with no status, or a status the chart doesn't know, follows its dates. The strip above the map counts the same phases (`restingCounts`).
- **The public's lean.** Against, for and split are defined once, in `PUBLIC_STANCE_SQL` (`api/routes/topic_caption_facts.py`), and both `caption-facts` and `/api/topics/{id}/outcomes` read it, so the headline and the "What happened" screen can't count the public two ways ([#1705](https://github.com/getcommunityone/open-navigator/issues/1705)). Before, `/outcomes` applied no certainty threshold and left out meetings with no item, so it said 249 against where the headline said 283.
- **States.** The recording-coverage count of state codes includes the District. `GET /api/coverage/recorded-meetings` returns `includes_dc`, and the page then says "50 states and DC", not "51 states".

## In the news on the Overview ([#1834](https://github.com/getcommunityone/open-navigator/issues/1834))

The Overview of the data center story and of every topic story ends with **In the news · `<scope>`**: up to five
local-government news headlines for the story's topic and place, newest first. Each shows the outlet and date, then the
headline as a link to our own story page (`/news/:id`, same tab,
[#5294](https://github.com/getcommunityone/open-navigator/issues/5294)), with the topic's own word marked. The source
links are on that page. A pasted story, which has only a search for its headline, also shows a labelled
**Search for this story** link. The scope label is the
page's own (`National`, a state, or a city on the data center story) and reads `?state=&city=` like the rest of the
story. A topic story is counted by state, so its news is the state's or the nation's, never a city's. With none, the
block says "No local-government news found for `<scope>` yet." On a phone the block waits behind "More on this screen"
(`data-fit-extra`) so the figure keeps the room.

Only headlines are held, and a headline is served only when all four tests pass:

1. **Jev's headline screen says a local government body acted** (`is_local_government_action`).
2. **The headline contains a word of its topic** (`curated_topics.keywords`, a whole word or phrase, any case). That word
   is what the card marks, so a result always shows why it matched.
3. **The headline passes the name gate.** It is withheld whole (never shown shortened) when any rule fires:
   - an **incident or person word** is in it (seed `news_withhold_terms`: arrested, charged, sues, killed, teen, student,
     victim, family, a health condition, a religion, an immigration status, and so on; whole words, any case; `ICE` in capitals only);
   - a **given name** is in it (seed `news_given_names`, the aggregate first-name list in `core_lib.privacy.given_names`;
     hyphens are split, any case, so Title Case and ALL-CAPS headlines are covered; words that are also ordinary
     words, seed `news_given_name_ordinary_words`, do not count; nor do the words inside a reviewed business or building
     name, seed `news_non_person_names`, such as "Rural King", though the same word elsewhere in the headline still
     does). The exception is a name that starts a full name
     ("first last") of a roster official of the story's state (the mart) or place (the API), or a reviewed public figure
     (`trending_term_public_figure`). A story that names no place has no official to excuse the name, so it is withheld;
   - an **initial** before a space ("J. Smith", "John A. Smith"; not "U.S." or "D.C.");
   - the headline is **mostly capital letters**;
   - the topic is about **schools** (slug has school, education or student): no headline is served;
   - the link is not `http(s)`.
4. **The publisher is not on the excluded list** (#5603, seed `news_excluded_source`). Two kinds of website are never served as
   news: hate sites (`hate`), and the outlets of groups that argue for one side of a question we cover, both sides alike
   (`advocacy`). See [Websites we never show as news](../development/news-paste-refresh.md#websites-we-never-show-as-news).

The gate is conservative and errs toward withholding: a place that is also a first name ("Fort Wayne", "Tyler") withholds its headline. It
does not look for bare surnames. A headline with a surname and no other cue ("Smith opposes the rezoning") can pass; the
Jev screen and the incident words make that low risk. A name not in the first-name list and with no incident word
can pass too.

Tests 1 to 4 run in the `news_story` mart (macro `news_gate` for test 3, one row per news item and topic, served as `public.news_story`),
so a headline that fails never reaches the published table. `GET /api/news` runs the same rules again with the
place's own officials (`core_lib.privacy.news_gate`, plus `NameRedactor`) as a second layer. Known answers (a Title Case
and an ALL-CAPS name, a surname with "arrested", an unlisted given name with an incident word, a hyphenated name, initials, a
teen, a school topic, a bad link must be withheld; "Duluth could set new data center regulations" must pass) are in
`dbt_project/tests/assert_news_gate_known_answers.sql` and `tests/test_api_news.py`. On the 178 candidates held on
December 4, 2026, the mart serves 135 rows (119 distinct headlines); it withholds 43 rows (31 for a given name, 8 for an incident
word, 5 for a school topic, 1 for capitals, 0 for initials or links; some fail two rules). The route takes `topic`, `state`, `city` and `limit`
(default 10, at most 50) and returns `items` (`news_item_id`, `title`, `title_marked`, `url`, `publisher`, `story_at`,
`state_code`), `total` (stories served in scope, before the limit) and `checked_through` (the newest story date held). See the
[news design](../development/news-podcast-linking-design.md).

Changed 5 Dec 2026 (#1697): the story bar has one Share control, left of Close, on the data center story and the topic stories. It opens the device's share sheet where there is one and otherwise copies the address and says "Link copied". The address is the story's path with `?state=&city=&screen=` and nothing else: tracking parameters and any other parameter are dropped (`buildStoryShareUrl`, tested). Nothing about the reader is sent anywhere; the click is not logged. It is a real button named "Share this story", 44px wide and tall.

Changed 5 Dec 2026 (#2016): the topic story maps (national, state and county or town) are colored from the position readings of one proposition, with one key and one set of words on all three. Teal means the public was mostly for, muted red mostly against, and plum means the topic was talked about but no clear public position is known (a split, meetings where no one spoke to it, or a place with too few meetings read). A place, county or state is teal or red only when it has enough meetings read and the side's readings were checked; then the color is the majority of its for versus against meetings. Grey means the topic came up but the meetings have not been read for positions yet (darker means more meetings), and blank means it did not come up. Where a side's readings have not been checked yet, no side is shown: the area is plum and the key and hover say "not checked yet". A Public / Council / All choice sits above the map and is carried in the address as `?side=` (public when absent); the label next to it always names the side shown. The map reads the topic's first proposition and states it ("Showing: ..."); `?proposition=` selects another. Every number comes from `/api/topics/{id}/state-map` and `/places`; with no reading, nothing is colored. Design: [Jev topic positions](../development/jev-topic-positions-design.md).

Changed 5 Dec 2026 (#2038): the Public / Council / All choice above a topic story's map is replaced by a **Compare:** menu in the map card's top-right corner, on the national and state maps: **All comments**, **Public comments**, **Voting officials**, and **Public vs. Voting Officials (Divergence)**, with an **Exclude neutral (no side)** checkbox that is enabled, and on, only in Divergence. The choice is carried in the address as `?compare=all|public|officials|divergence` and `&neutral=exclude|include` (exclude when absent); old `?side=` links still work (public, council or officials, all). The key reads Spoke against (red), Spoke for (teal), Spoke, no side (plum), the grey ramp for meetings not read yet, and "We record meetings here; this didn't come up" (light grey); in Divergence it adds "Highlighted: Significant divergence (Public vs. Officials, excluding neutral)", drawn as an orange outline and soft tint over the state (national map) or county (state map). An area is highlighted only when, on the same proposition, both the public and the voting officials have a published reading (the floor and the known-answer check passed), each with at least 5 meetings that took a position (no-side meetings left out unless "Exclude neutral" is cleared) and a side holding more than half of them, and the two sides are opposite. Its hover or tap note reads, from the real counts, "Public: 82% Against · Officials: 71% For (DIVERGENCE) · 38 meetings" (`<n>` meetings is the larger of the two axes' meetings with enough evidence in the area). Until the officials' readings are checked, **Voting officials** and **Divergence** show every read area as "not checked yet" and highlight nothing; they switch on by themselves, per proposition, once its officials axis validates. The numbers come from `GET /api/topics/{id}/divergence?state=&neutral=&proposition=` (per state, or per county of `state`; the rule is SQL over `proposition_area_summary`'s `public_presence` and `officials` axes), and the page reads the state map, meetings and caption facts for the side the menu names (all, public, council), so label and data move together. In Divergence the colors are the public's reading. Rule and fields: [#2038](https://github.com/getcommunityone/open-navigator/issues/2038).

Changed 6 Dec 2026 (#2038, review): "not checked yet" is now drawn as a light neutral with a diagonal hatch, on the national, state and county maps and in the key, so it can't be read as plum ("Spoke, no side"). "All comments" no longer folds in the voting officials until their readings are validated: it reads the public's alone, and says so ("Officials' readings aren't checked yet, so All shows the public's readings"); it switches back to the combined reading by itself when they validate. Above the map there is at most one short status line; the scope label and the proposition read moved into "How to read this map".

Changed 6 Dec 2026 (#2068): a story map is never drawn half-mounted. The boxes still mount a slice per frame (#1458), but the map stays hidden, at its final size, until every box is there, then shows whole in one short fade (none under reduced motion). Before, switching Alabama to National drew the top rows of the national grid as a thin band for seconds, and the Alabama county map showed grey boxes among coloured ones while it filled. A click on a county keeps its card and outline open only when the county has a card to keep; a county with none (for example "Franklin County: no meetings found") clears as the pointer leaves. The rest of the map dims around the county shown only while the pointer is on the map or its card (or a keyboard or touch selection is active), so a click never leaves the map faded. Check: `web_app/e2e/drill-zoom.check.mjs`.

Changed 6 Dec 2026 (#2042): the Data Center Story's national and state county maps read the same v4 position readings as the topic stories, for the data centers topic (`GET /api/topics/100001/state-map`, `/places`, `/divergence`; one proposition at a time, the topic's first by default), with the **Compare:** menu, `?compare=` and `&neutral=` in the address, and the shared key. A state or county is teal or red only when its reading is published and at least 5 meetings took a position with more than half on one side. The headline, conclusion and the counts under the map still read the data-center meeting and speaker marts (2,562 meetings that mention data centers, against the 1,800 the topic's readings cover), which the Compare menu does not change; the Overview says so under the map, with both real counts, rather than letting one stand for the other. Owner decision, for the topic stories too: **Exclude neutral (no side)** is enabled in every Compare mode and ticked by default. Ticked, an area with readings but no clear side is drawn in the "came up" grey, not plum, and the key drops "Spoke, no side" (the grey is worded "Came up, but not read for positions yet, or no clear side"); unticked, plum comes back. The light tint for areas where 2 to 4 meetings all took one side ([#2074](https://github.com/getcommunityone/open-navigator/issues/2074)) is a one-sided signal, not neutral, so it shows whether or not neutral is excluded, with its "Leans for / Leans against" key entries. In Divergence the box keeps its meaning (no-side meetings are left out of each side's base), and the divergence rule is unchanged. The address carries `neutral=include` when unticked, nothing when ticked. Both greys stay: the meetings ramp, and "We record meetings here; this didn't come up".

Changed 6 Dec 2026 (#2077): the Data Center Story's Overview headline, conclusion and counts read the same meetings as its map. `GET /api/topics/data-centers/caption-facts` now honours `side` and `proposition` and reads the v4 readings (`proposition_area_summary`, `proposition_place_summary`, `proposition_meeting_reading`) as for any topic; `meetings` is the figure the map title states (`topic_meeting_year`, the sum of the states nationally), so the headline's count equals the map's: 1,800 nationally and 46 in Virginia at the time of writing, where the data-center mention marts had 2,562 and 50. The response keeps its shape. The fields that have no v4 equivalent (`speakers`, `votes`, `caption_comments`, `classifier_speakers`, from `data_center_meeting_position`, `_decision` and `_comment`) stay and are labelled by a new `v1_basis` object (`source`, `meetings` in scope, `covers`), so the page can say they count the wider set of meetings whose records mention data centers. A data-centers topic with no v4 readings keeps the v1 answer (`reading: "v1"`, `v1_basis: null`). On the Overview the lead count in the row of counts is the map's meetings and the row's note says so; the passages count says how many mention-set meetings it is quoted from; the "Communities are saying no" and "Officials don't always listen" points read the same readings as the map for the active Compare menu, and "Projects are being stopped" says in its own sentence that it counts recorded decisions, a different set. The note under the map that explained why two numbers differed is removed. Every home map (the data-center hero and the topic story cards) reads the same readings as the story through `useTopicReading`, with the shared key and the **Compare:** menu, **Exclude neutral** ticked by default, `?compare=` and `&neutral=` in the address, and the county map `/places` at state scope; the headline reads the same side; the speakers' own words stay only as the hover-card quotes. Two figures still read the data-center marts and say so: the counted-speaker lines ("counted by hand") and the list behind the officials-against-the-public count ([#2077](https://github.com/getcommunityone/open-navigator/issues/2077)).

Changed 7 Dec 2026 (#2400): a state coloured on the national data-centers map is coloured when you drill into it. The national map colours a state from the speakers counted in `data_center_meeting_position` (`GET /api/data-centers/positions` → `by_state`, with the caption-shape fallback where the state has no analysed speaker), while the drilled map draws `GET /api/topics/100001/places`, whose sides come from the topic readings and were empty for every Alabama place. `GET /api/data-centers/positions?state=XX` now also returns `by_place`: one row per government in the state (`jurisdiction_id`, `jurisdiction_name`, `speakers_for`, `speakers_against`, `speakers_question`, `speakers_neutral`, `meetings`), from the same rows and the same fallback as `by_state`. The mart has no government id, so the meeting's `jurisdiction_name` is matched to `jurisdictions` by the rule `/places` uses, and the ids line up with its rows; a meeting whose government can't be matched to a drawable jurisdiction is left out, so the places add up to the state's `by_state` counts apart from those. On a data-centers state map, places with no side of their own take those speaker counts (a state a v1 reading already coloured keeps its reading, since its counts are meetings, not speakers). Where the v4 readings colour nothing in the state, the map draws the speakers instead, with the Compare menu and its notes left off, so the key and the colours count the same thing. When the state's sides still can't be placed on any town, the map never shows an empty comments layer: it shows the towns with meetings and a note with the state-wide split, for example "Across Alabama: 6 against, 9 for; not yet placed on towns." (on the home page too, where the side panel is hidden). A state with no meetings and no speakers on record no longer drills from the national map to its counties.

**Changed 16 Dec 2026 ([#1918](https://github.com/getcommunityone/open-navigator/issues/1918)), first slice:** recorded coverage per county is served, so the county map can later tell "we record meetings here; this didn't come up" from "no recordings from here yet", as the state maps do since #1693. The dbt model `recorded_meeting_county` (gold, published to `public`; grain one row per `county_geoid` with at least one recorded meeting; PK `county_geoid`; FK `county_jurisdiction_id` → `jurisdictions`; columns `county`, `state_code`, `state`, `governments`, `meetings`) sums `recorded_meeting_year` over each county's governments. A county government is its own county; a city, town or school district is placed by `place_county` (#3511: towns by the county code in their geoid, cities by overlaying the Census place and county boundaries, school districts by their point), so the API needs no point-in-polygon. A city in two counties counts in both, so a state's counties can sum to more than its total. `GET /api/coverage/recorded-meetings/by-county?state=VA` returns `{state_code, available, counties: [{county_geoid, county, governments, meetings}]}`; a county absent from `counties` has no recordings only when `available` is true. The county map still keeps its single key entry and `COVERAGE_NOTE` until the next slice reads this route.
