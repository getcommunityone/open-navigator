---
id: map-colour-rule
title: Map colour rule
description: What green and red mean on the topic maps, the per-proposition direction table, All questions merged by colour, and proportional squares.
sidebar_label: Map colour rule
---

# Map colour rule (#2134)

**Changed 14 Dec 2026 (#3566, owner: "meaningful red and green"):** the "for" colour is a real green, `STANCE_GREEN`
`#15803D` (5.0:1 on white), in place of the house teal `#0F766E`, which is the site's accent colour for links and buttons
and read as a brand colour rather than a side. Red is unchanged. The constant lives in `web_app/src/utils/houseTheme.ts`;
`BOX_COLORS.for` and the tone charts' `--for` variable both read it, and `stanceColourRule.test.ts` keeps them equal.
Code names such as `tealShort` keep their old spelling; every word a reader sees says green. Older sections below that
name teal record what the site drew at the time.

## One rule: colour by what the action means for the problem

On every v4 topic map (national, state, county) green means the meetings backed the side that **protects
residents, neighbours and vulnerable people**, and red means they backed the side that **favours developers and outside
operators, enforcement or surveillance**. The owner's words (December 6, 2026): "green is pro homeless, green is anti
developer". The direction is decided by what the action means for the people the topic is about, not by its verb:
"adding evacuations" or "adopting camping rules" is red.

**Data centers are the exception the owner set:** against a data center is red (December 6, 2026, #2167), the same as on
the speaker maps, so approving a project or its site is green. **Flock and license plate readers follow the same
exception** (owner, December 14, 2026, #3534: "Against flock or license plate readers should be red"): against the
cameras is red, so wanting them (`q-cameras`, `p1-procure`) is green, and limits on the data or removing the readers
(`p2-limits`, `p3-remove`), the side against them, are red. Under All questions red is "Opposed them or asked for limits".

- A proposition whose action is **support** draws "for" green and "against" red.
- A proposition whose action is a **restriction** draws "for" red and "against" green. The key keeps its words
  ("For: clear or close a specific encampment") and only the swatch moves.
- A proposition not in the table keeps the original meaning (for is green).

The table lives in `web_app/src/utils/propositionColor.ts`. It is set by hand and never inferred from wording. The map
learns the proposition from the `proposition` slug the positions and places APIs return.

## Direction table

| Proposition | For is drawn | Reason | Status |
|---|---|---|---|
| `homelessness-and-shelters.p1-continue-existing` | green (support) | keeps shelter, housing and services running for people experiencing homelessness | set |
| `homelessness-and-shelters.p2-add-new-capacity` | green (support) | adds shelter, housing or service capacity for people experiencing homelessness | set |
| `homelessness-and-shelters.p3-camping-rules` | red (restrict) | camping rules limit where people can stay, even when worded as "adopt" or "tighten" | set |
| `homelessness-and-shelters.p4-clear-encampment` | red (restrict) | clearing an encampment removes people from a site, even when worded as an action to take | set |
| `homelessness-and-shelters.p5-site` | green (support) | approving a shelter, service or housing site adds help for people experiencing homelessness | set |
| `homelessness-and-shelters.p6-relocate-out` | red (restrict) | sending people out of town or limiting help to local residents removes people experiencing homelessness (#2102) | proposed, owner to confirm |
| `homeless-encampments.p1-camping-rules` | red (restrict) | camping rules limit where people can stay, even when worded as "adopt" or "tighten" | set |
| `homeless-encampments.p2-clear-encampment` | red (restrict) | clearing an encampment removes people from a site, even when worded as an action to take | set |
| `homeless-encampments.p3-site` | green (support) | approving a shelter, service or housing site adds help for people experiencing homelessness | set |
| `data-centers.p1-approve-project` | green (support) | against a data center is red (owner), so approving the project draws green | set (owner, 2026-12-06, #2167) |
| `data-centers.p2-siting` | green (support) | against a data center is red (owner), so approving the proposed site draws green | set (owner, 2026-12-06, #2167) |
| `data-centers.p3-mitigation` | red (restrict) | water, power or utility-rate requirements are conditions on the data center | set (owner, 2026-12-06, #2167) |
| `license-plate-readers.q-cameras` | green (support) | against the cameras is red (owner), so wanting them draws green | set (owner, 2026-12-14, #3534) |
| `license-plate-readers.p1-procure` | green (support) | against the cameras is red (owner), so buying, renewing or expanding readers draws green | set (owner, 2026-12-14, #3534) |
| `license-plate-readers.p2-limits` | red (restrict) | limits on the data are the side against the cameras, which is red (owner) | set (owner, 2026-12-14, #3534) |
| `license-plate-readers.p3-remove` | red (restrict) | removing readers is the side against the cameras, which is red (owner) | set (owner, 2026-12-14, #3534) |
| `short-term-rentals.p1-permit` | red (restrict) | a permit sides with the rental operator over neighbours and long-term housing | set (owner's rule, 2026-12-06) |
| `short-term-rentals.p2-operating-rules` | green (support) | operating rules protect neighbours | set (owner's rule, 2026-12-06) |
| `short-term-rentals.p3-moratorium-cap` | green (support) | a moratorium or cap protects neighbourhoods and long-term housing | set (owner's rule, 2026-12-06) |
| `traffic-safety.p1-install-measure` | green (support) | a crosswalk, signal, sign or calming measure protects people on the street | set (owner's rule, 2026-12-06) |
| `traffic-safety.p2-lower-speed-limit` | green (support) | a lower speed limit protects pedestrians, cyclists and neighbours | set (owner's rule, 2026-12-06) |
| `traffic-safety.p3-safety-plan` | green (support) | a safety plan protects people on the street | set (owner's rule, 2026-12-06) |
| `traffic-safety.p4-location-design` | green (support) | approving the location or design lets a safety measure go ahead | set (owner's rule, 2026-12-06) |

Homelessness and shelters: helping people experiencing homelessness (services, capacity, shelter sites) is support;
enforcement and removal (camping rules, clearing encampments, sweeps) is restrict, even when phrased as adding.

## All questions: merged by colour (#2592, 2026-12-08)

Owner, 2026-12-08: "we need an all questions option under each topic since the questions data is spotty at the local
level ... probably should default to all questions per topic." Read one question at a time, most counties have no reading
of their own and stay grey, even where the public took a side on another question about the same topic.

- **The Question menu's first option is "All questions"**, and it is the default (no `?proposition=`, or
  `?proposition=all`). A question the reader picks still wins. The option appears only where **every** question of the
  topic has a row in the direction table above (today: homelessness and shelters, homeless encampments, data centers,
  license plate readers, short-term rentals, traffic safety). Other topics (bike lanes, parks, ...) keep the per-question
  map and the #2101 / #2123 default, because merging a question with no set direction would be a guess.
- **Merged by colour, never by raw for / against.** Each reading is turned to its colour side by its question's direction:
  on a `support` question for = green and against = red, on a `restrict` question the other way round. Per meeting and
  axis, a meeting with only green-side readings counts green, one with only red-side readings counts red, and one with both
  counts split. Silent and thin readings follow the usual rules. Example: a data center meeting for the project (p1,
  support: green) and for water conditions on it (p3, restrict: red) is split, not two meetings and not a cancel-out.
- **The card and hover words follow the legend (#2944, 2026-12-09).** Under All questions the counts are colour sides, and
  green can mean against the topic (on short-term rentals green is "Backed rules, caps or pauses on rentals"). So the card's
  Public and Officials rows and the county hover line name each count in the legend's short words (`tealShort`,
  `redShort` in `web_app/src/utils/allQuestionsWords.ts`): "6 backed limits · 0 backed buying", never "6 for". With one
  question picked they keep "for" and "against" that question.
- **API.** `proposition=all` is a reserved value on `/api/topics/{id}/state-map`, `/places`, `/divergence`, `/meetings`,
  `/api/topics/{topic}/positions` and the caption facts; `/default-proposition` answers `all` with
  `default_reason: all_questions`. In an `all` response, `proposition` is `"all"` and for / against mean green side / red
  side. `all` on a topic without a full direction table is a 422. The direction table is mirrored in
  `api/topic_readings.py` (`PROPOSITION_DIRECTION`), and a test checks it equals `propositionColor.ts`.
- **Publish gate.** A place, county or state is coloured under All questions where it passes the publish rule (floor and
  validation) on at least one of the topic's questions for the side's axis. The merged reading has at least as many
  meetings as any one question, so the floor still holds. County and state counts are rolled up from the readings (the
  summary marts are per question), with the marts' own county placement (a county by its geoid, a city or town by
  `jurisdiction_county_crosswalk`, nothing else placed).
- **Key words.** The key says what green and red backed across the questions, never "for" or "against" one question that
  isn't chosen. The words are fixed per topic in `web_app/src/utils/allQuestionsWords.ts` (data centers: green "Backed data
  center projects or sites", red "Opposed them or asked for conditions"). The card's rows use short words from the same
  table (data centers: "backed" and "opposed or conditions"), and the red word names the conditions too, because red also
  counts meetings that asked for conditions on a project (#2167, #4568).
- **The map card names the question.** With one question chosen, the card says "Question: ..." so its counts are read
  for that question.
- **The title carries the count** (owner: "The number for meetings should be larger"): "**2,493** meetings where data
  centers came up nationwide", "**89** meetings where data centers came up · Alabama", with the number in large type.
  Hovering a state on the national map switches the number and place to that state's. It is the same number as the
  card's Meetings row: since #2592 every v4 topic's caption facts count meetings as the map does (`topic_meeting_year`,
  the states' sum nationally), as data centers already did (#2077). No count: the title keeps its words.

## Proportional squares

An area is no longer 100% one colour. A publishable area (state or county) with at least five meetings that took a position
splits its squares by share of for and against (and no-side, only when "Leave no-side places grey" is off; the box was "Exclude neutral" until #4566), by largest remainder, so
6 for and 4 against over 50 squares is 30 and 20. A side with meetings gets at least one square when there are enough.
The split is deterministic (`readingSquareSplit` in `readingKey.ts`, built on `boxSplit.ts`).

- Two to four meetings, all one side: one light colour, as before.
- Not publishable, or read but not validated: as before (plum or hatched "not checked yet").
- Unread areas, and areas with no clear side while neutral is excluded: grey. On a map that shows a reading (the home
  map's default) that is one grey, the key's "Unknown", whatever the meeting count (#2635): the darker-by-meetings shades
  had no key entry of their own. A map with no reading keeps the darker-by-meetings ramp and its "darker = more meetings" key.

## Every home topic map drills the same way (#2717, 2026-12-08)

The data center card, the topic story cards and the candidate topic card build their map's props in one place
(`buildTopicMapProps`, `web_app/src/components/home/topicMapProps.tsx`). National squares drill into the state's
counties, shaded by the topic's county reading; the title is the meeting-count strip (#2716); a county's hover card and
the numbers card rows sit in the text column. A topic with no county reading served draws its counties in the one grey
("Unknown", see above), never invented shades. A card that has no reading at all (a candidate topic) passes none, and its
counties are grey too. Only data centers (sites) and plate readers (cameras) have a locations layer.

## Locations layers draw no teal (#2801, 2026-12-09)

A locations layer (data center sites, shelters, job centers) is not a reading, so it never uses the reading colours. A count of
places, whether a state's circle on the national map or a cluster of nearby places on a state's map, is one solid slate
circle (`CLUSTER_FILL`, `#354F52`) with a white ring, a shadow and the number in white. The national circles used to be
teal (`#2A9D8F`), which read as "for" (owner, 2026-12-09).

## Locations layers draw shaded shapes until street level (#4023, 2026-12-15)

Owner, 2026-12-15: "we need to show the state level shaded maps unless we are truly at street level in all of the tabs".
Every locations layer sits on our own shapes: the states nationally, the state's counties on a drilled state, each in one
plain fill (a count of places is not a reading, so the counties are never shaded by it). The road map appears only at
street level.

- Data center sites, shelters and job centers already did this on the SVG maps (#2454): a click opens the street drill.
- Health centers and cameras are server-clustered Leaflet maps. They share `AreaBasemap`, which draws the shapes below zoom
  12 (`STREET_MAP_ZOOM`) and the road map from there in. Zooming out brings the shapes back. A state never opens at street
  level, however small it is.
- If the shapes can't be loaded, the road map shows instead, so the map is never blank.
- The key names the shape colour while it is drawn (`areaKey`) and drops it at street level.
- A new clustered locations layer uses `AreaBasemap` too, never its own `TileLayer`.

## Site marks differ by shape, not only colour (#2845, 9 Dec 2026)

Data center sites keep the slate site ink, and their status is told by shape: a square for an operating site with a
matched building, a diamond for one without, a triangle for under construction, an outline diamond for planned. A reader
who can't tell the two slate greens apart still reads every status. Still no teal or red on a locations layer.

**Changed 9 Dec 2026 (#2902):** the marks also differ by colour. Operating with a matched building is amber
(`BUILDING_INK` #B45309, shared with its building outline), operating without is slate (#354F52), under construction is
blue (`CONSTRUCTION_INK` #2563EB), and planned is white with a slate edge. A test keeps all four distinct and off the
for and against colours (`BOX_COLORS`).

**Changed 10 Dec 2026 (#3108, owner):** operating is blue and under construction is orange, like a roadwork sign. Operating
with a matched building is blue (`BUILDING_INK` #2563EB, shared with its building outline, which is now blue too), operating
without is navy (`OPERATING_INK` #1E3A8A), under construction is orange (`CONSTRUCTION_INK` #EA580C), and planned stays
white with a slate edge. No filled pin uses the slate of the numbered cluster circles (`CLUSTER_FILL`), so an operating
pin never reads as a cluster. A test checks this.

**Changed 11 Dec 2026 (#3101, owner):** the locations ink is dark grey (`SITE_INK` #374151), not slate green, which read as a
side. It colours the numbered group circles (`CLUSTER_FILL`), the planned outline, the camera pins (`CAMERA_COLOR`), the
health center pins (`HEALTH_COLOR`, teal before) and the building dialog's pin. A test (`locationsInk3101.test.ts`)
keeps it apart from the status colours.

## Counties with no side shade by their meetings (#2952, 2026-12-09)

Owner, 2026-12-09, on Alabama data centers (140 meetings in 20 counties, sides in 3): "a map where 95% of our meetings
have nothing is worthless." Before this, a drilled state with any sided county painted every other county one grey,
whether it had 38 meetings or none, so a few sides hid the rest. The meetings shading of #2916 applied only when no
county anywhere had a side.

Now on a drilled state's Comments map (home and story), each county shows one thing:

1. **Green or red** where its own meetings took a side, as set out above.
2. **Else a blue ramp by its real meetings on the topic**, scaled to the busiest such county in the state. This includes
   a county with a reading where no side leads. The ramp is `NO_SIDE_RAMP`
   (`web_app/src/components/home/shapeMeasure.ts`), built from the house light blue `#7FA6D6`, so it never reads as
   the stance green or red.
3. **Else the plain base:** no meetings found.

The key names the ramp with its range ("Meetings on data centers, no clear side: 1 to 38") in place of the grey
"Unknown" row (`withNoSideMeetings`, `meetingsNoSideKey`). With no side anywhere, the #2916 view is unchanged.

**Changed 11 Dec 2026 (#3173):** the key said "no side taken", but a split county (the public spoke for and against)
is on the ramp too, so the key now says "no clear side", which is true of both.

**Changed 11 Dec 2026 (#3202, owner): the ramp is a share, not a count.** Owner, on the home map's key "Meetings on jobs
and workforce, no clear side: 1 to 4,051": "we need the colors to be weighted ... otherwise it will always look skewed.
Put details of the calculation in the (i), not on the legend." A raw count ranks our recording coverage (California,
where we record 42,832 meetings, was always the darkest state), so the ramp now shades by the **share of an area's
recorded meetings that were on the topic**: meetings on the topic (`topic_meeting_year`) divided by recorded meetings
(`recorded_meeting_year`), the same governments matched by the same name, over every year we have (see
[Trend measures](trend-measures.md)).

- **Where:** the no-side ramp (`NO_SIDE_RAMP`) and the no-sides meetings view (`MEETINGS_RAMP`), on the national map
  (states), a drilled state (counties) on the home page, and the story pages' county map (`StoryCountyMap`). Green and
  red are unchanged.
- **Also (#3216):** the story pages' national square map (`StoryStatesMap`) outside the reads view now shades its
  meetings colour the same way, through `areaShare` / `shareFill` / `shareKey` / `shareLine`, with the same floor and a
  plain "Too few meetings to compare" row. Its key no longer says "darker = more meetings" where a share is drawn. A
  state with no recorded count served keeps the plain treatment, never a count shade, when the share is drawn.
- **The floor:** an area with fewer than 20 recorded meetings, or fewer than 3 on the topic, stays plain
  (`MEETINGS_NONE`). Its hover says so in plain words ("2 of 70 meetings we recorded were on jobs and workforce: too few
  to compare"; "Too few recorded meetings here (12) to compare").
- **The steps:** areas are ranked by share, lowest the lightest step and highest the darkest (ties share a step), so
  one outlier does not wash the rest into the lightest step.
- **The key is short:** "Share of meetings on jobs and workforce: lower → higher", plus "Too few meetings to compare"
  when an area is left plain. No numbers on the key.
- **The ⓘ** (`shareBasis`, in the reads' `HowCalculated`) gives it in one plain sentence, keeping the ⓘ to four
  (#3194): the measure, the years, the floor and the place's own counts ("Other places are shaded by the share of all
  the meetings we recorded there, every year we have, that mentioned jobs and workforce (in Alabama, 479 of 10,388, or
  4.6%): darker means a larger share, and a place stays plain with fewer than 20 recorded meetings or 3 on jobs and
  workforce, too few to compare."). A place below the floor gets its counts and "too few to compare", never a
  percentage.
- **Maps without the reads** carry the same sentence behind an ⓘ: "How the shading works ⓘ" over the home map, and the
  title's ⓘ on the story pages' county map. Where the map fell back to the count, the sentence says it is a count.
- **Raw counts stay in the hover** ("99 of 1,307 meetings we recorded were on jobs and workforce (7.6%)") and in the
  numbers card. The ramp falls back to the raw count only where the API serves no recorded meetings for the whole scope;
  the key then keeps the old "1 to N" count wording.
- **Contract:** `GET /api/topics/{id}/states` gives each state `recorded_meetings`; `GET /api/topics/{id}/places`
  gives `recorded_places` (every government with recorded meetings in the state, with its meetings on the topic, placed
  on a county like `by_place`) and `by_place[].recorded_meetings`. Both are null when `recorded_meeting_year` can't be
  read. Code: `areaShare`, `shareFill`, `shareKey`, `shareLine`, `recordedCountyShares` in
  `web_app/src/components/home/shapeMeasure.ts`.

## Home topic maps read the checked Claude reads (#3077, 2026-12-11)

Owner, 2026-12-10: "I want the maps to make sense for Alabama" and "I don't see the new questions here". The home topic
maps (`HomeTopicStoryCard`, `HomeDataStories`, `HomeCandidateTopicCard`) now take their Comments layer from the Claude
meeting reads (`/api/topics/{topic}/question-readings`, [Meeting reading tables](meeting-reading-tables.md)), not from
Jev.

- **Question menu on all 7 Tier 1 topics.** The menu lists the topic's questions from `topic_question` plus All
  questions, and keeps the choice in the URL as `proposition`. It opens on the question where the public took a side in
  the most meetings in the state, else on All questions.
- **Colour only where the public took a side on the question shown.** The same rule as above, with the read meetings as
  input: 5 or more meetings where the public took a side and a majority one way is full colour; 1 to 4, all one way, is
  the lighter tint; a split is not coloured. Under All questions nothing is coloured, because one question's for can be
  another's against.
- **Everything else is the meetings shading** of #2952: counties (states, on the national map) light to dark by the
  share of their recorded meetings on the topic (#3202, above); below 20 recorded or 3 topic meetings stays plain.
- **The key names only what is drawn.** For and against rows show only when a county has that full colour, and the
  lighter row names its side ("Lighter: 1–4 meetings took a side, mostly for") (`readsDrawnKey`).
- **Plain words over the map** say what the reads show: a lean only with 5 or more sided meetings and a majority
  ("Most Alabama meetings where the public took a side were for it: 8 of 8"); below that the plain count and "Too few to
  say which way Alabama leans"; a split is called split. Hovering a county gives its own line and quotes, each opening
  our meeting page at the quoted second: the hover card, on phone and in the desktop left-column slot, carries
  "Open the meeting at m:ss →" to `/meetings/video/<video_id>?t=<start_seconds>`, and no link when a quote has no
  `video_id` (#3161).
- **The hover card by the pointer names the quote's side** (owner, 2026-12-11, #3295). On the national map, that's the
  state's quote; on a drilled state map, the county's. It shows "Spoke for" or "Spoke against" for a speaker, or
  "Public for" or "Public against" for a meeting passage, in the same stance colours as the left card's position chip.
  It changes as Previous and Next step through the quotes. A question, a split meeting, a vote or a quote with no
  recorded side gets no chip; we never guess a side (`cardSide`).
- **The Question menu keeps its words** (owner, 2026-12-12, #3351: "The question does not fit on the screen"). A dropdown
  can't wrap, so the question keeps at least 22rem (or the whole row when narrower). When the Question and Compare menus
  don't both fit, Compare moves to the next line (`ReadsMenus`).
- **The ⓘ is four plain sentences** (owner, 2026-12-11, #3194: the earlier eight-sentence version was "too much and
  complicated for regular people"). It says how many meetings we listened to here, what a colour means for the question
  shown (and that a lighter colour means fewer than 5 meetings), how the other places are shaded, and that every quote is
  checked word for word against the recording (`readsBasis`). It doesn't explain the read count against the map's count,
  or the pipeline. Under All questions, the second sentence asks the reader to pick a question.

`meetings_read` is the meetings read at the governments that are on the topic (#3157): a meeting our transcripts tie to
the topic (`topic_transcript_link`) or one whose reading found a side or a vote on it. `meetings_found` includes those
same meetings, so read is never more than found (a dbt test). Since #3176 the ⓘ no longer prints `meetings_found` (see
below), and since #3194 it doesn't explain the counts at all. The plain words still give only the sides. The card's caption above the map reads the
caption facts with every Jev reading taken out (`withoutJevReadings`: public lean, presence and silence, officials' positions, disagreement, wider scopes,
classifier sides), so it says only what our own records count (meetings, counted speakers, votes); the rest of the site
is #3044.

## One count of meetings on the topic per screen (#3176, 2026-12-11)

On `/?state=AL`, data centers, the card said "107 meetings in Alabama where data centers came up" and the map's ⓘ said
"out of the 95 meetings found on it". Every Tier 1 topic disagreed the same way (rentals 380 against 222, health care
176 against 306), because two sources were counting:

- **The single source of "meetings on the topic" is `topic_meeting_year`.** The card (`/api/topics/{topic}/caption-facts`,
  `_fetch_topic_state_counts`), the map's meetings KPI, the county hover line ("N meetings where X came up") and the
  county and state shading (`/api/topics/{id}/places`, `_fetch_topic_places`, rolled up to counties in the browser) all
  read it. For data centers it holds `data_center_meeting_mention`, less the meetings `data_center_meeting_lean` marks
  `excluded_no_item`; for every other topic, the transcript keyword matches (`int_transcript_keyword_topic`).
- **The ⓘ never prints a second total.** `question-readings` keeps `meetings_found` (`topic_place_meeting` plus the
  meetings only the reads found) for the check that read is never more than found, but the home map no longer shows it.
- **The ⓘ states the meetings read on their own, never "read R of N".** The meetings read are not a subset of the map's
  count: in Alabama, 5 of the 33 data-center meetings read are meetings `data_center_meeting_lean` left out, and on other
  topics the extra meetings are ones only the reads found (traffic safety: 11 of 88). So the ⓘ says "Read so far: 33
  meetings on data centers in Alabama", then names the map's count for the same place (the drilled state, or the hovered
  county): "The map counts 107 meetings on data centers in Alabama, the ones whose transcripts name it. Not every meeting
  read is among them: our reading can find data centers in a meeting that count leaves out." The national ⓘ states the
  reads only (`readsBasis`, `web_app/src/components/home/questionReads.ts`).

## The left column's sides row (#3179, 2026-12-11)

Owner, 2026-12-11: "we need some kind of kpi for the counts that are green and red on the left based on what is selected
national or state". Under the meeting counts at the top of the home page's left panel (wide screens), a row gives the
meetings where the public took a side on the question shown: "Meetings we read in Alabama where the public spoke: 1 for it,
2 against it, 2 both ways".

- **The same counts as the plain words over the map.** It reads the same `question-readings` answer
  (`useQuestionReads`): the national totals with nothing pointed at (named by the states read, as the headline is), the
  hovered state's own row on the national map, the drilled state's totals, and the hovered county's row on a drilled map.
  Pointing changes only the reading (#2630). Helpers: `sidesKpi`, `nationalSidesKpi` in
  `web_app/src/components/home/questionReads.ts`; the row is `SidesKpiRow.tsx`.
- **The map's colours.** For and against carry the swatches the map draws them in (`readingColor`, full colour), so on a
  restrict question "for" is red. Both ways has no swatch: the map does not colour a split.
- **Nothing made up.** Under All questions there is no row (the map draws no side either); while the reads load there is
  none; a place with no meeting read shows "No meetings read in California yet" and "—", never 0.
- The measure, the source and what isn't read yet stay behind the ⓘ on the line over the map.
- **The two counts filter the map (owner 2026-12-11, #3307).** On the Comments layer with one question shown, "spoke against"
  and "spoke for" are buttons (`aria-pressed`). A press sets `?spoke=against|for` (a second press, or the chip's ✕, clears
  it); the parameter survives a refresh, back and a drill from the national map into a state, and is ignored (not cleared)
  under All questions, Official votes and Officials vs. public, which have no toggle. A place (a state on the national map, a
  county on a drilled one) is drawn in that side's full colour when at least one person spoke that way there
  (`public_speakers_<side> > 0`), every other place plain. It is one flat colour with no ramp: raw speaker counts rank our
  coverage, so they never shade a place. The key names only those two things, the plain words over the map name the
  filter ("People spoke against it in 9 Alabama counties."), the hover card steps through only that side's checked quotes
  from the public, and a short list under the row ("What people who spoke against said": up to five quotes, each with
  "First L.", the place and a link to our meeting page at the quoted second) says how much it shows ("5 of the 23 quotes we
  checked · 48 people spoke against"), never implying it is everyone.


## Compare layers on the home topic maps (#3195, 2026-12-11)

Owner, 2026-12-11, on the Alabama data-centers map: "our map is still pretty much worthless. We want to add our old
filters of public comment, official votes and divergence, plus new ones for where we have surveys on the subject." Since
#3158 the home maps read the checked Claude meeting reads and showed only Public comments. A Compare menu now sits beside
the Question menu, national and drilled, kept in the URL as `?compare=` (`public` is the default and is left out;
the story pages' `officials` reads as `votes`). One layer is drawn at a time, all from the checked reads
(`/api/topics/{topic}/question-readings`), never Jev (#3044). Code: `web_app/src/components/home/compareLayers.ts`,
the menu `ReadsLayerMenu.tsx`.

| Layer | Drawn from | Colours |
|---|---|---|
| Public comments (default) | the public's sides, as above | green / red, the no-side meetings ramp |
| Official votes | `meeting_reading_vote`, votes on agenda items Pass 2 filed under the topic, plus Open Publica votes (`openpublica_meeting_vote`, data centers only) | rust `#8C3A12` split (a tallied vote with at least one no), warm grey `#8A817C` unanimous (neutral, so only a split stands out; green would read as "for") (tallied, no no); where no vote has a tally, ochre `#B07A12` passed, navy `#36489F` failed, slate `#354F52` some of each (#3285) |
| Officials vs. public | `meeting_reading_side`, officials' and the public's sides in the same meeting on the question shown | orange `#C2410C` officials went against the public, grey `#9AA5A9` same side |
| Survey | `survey_measure` (#3112), only on a topic with a measure | the survey map's own ramp |

- **Votes are coloured by outcome, never by side.** A vote is on an item, not on a question: of the 30 data-center
  agenda items read, Pass 2 tied 1 to a question (Athens's M2 conditional-use amendment, `p2-siting`), and
  `meeting_reading_vote` does not carry that link, so one vote could not make a side layer. "Passed" is not "for": in
  Alabama 5 of the 11 data-center votes that passed were moratoria, a suspension or a referral to prohibit them, and
  others approved a project, regulated them in the zoning code or lifted a moratorium. So the key says "Votes passed" and the ⓘ says passed is not a side. The votes are the same whichever
  question is picked, so under Official votes the Question menu is not drawn. A vote put off, tabled or withdrawn is
  listed in the county's card and not coloured.
- **Officials vs. public counts meetings, not votes.** A meeting counts where officials and members of the public both
  took a side on the question (under All questions, on any of the topic's questions). Officials went against the public
  where the officials took only one side and the public only the other; the same side where both took only the same one.
  A meeting where either spoke both ways is counted as both taking a side, and neither colour.
- **No colour without data.** Each layer colours only the areas with something to show; the rest are a pale grey
  (`LAYER_BASE` `#E7EBEE`, the squares' grey nationally), with no meetings shading under them, and the key names only the
  colours drawn. An option with nothing to draw for the scope is disabled in the menu with plain words
  ("Official votes (no vote on data centers read in Texas yet)"), and a URL that asks for it shows Public comments.
- **Plain words and the ⓘ follow the layer.** "In the meetings we read in Alabama, 11 votes on data centers passed and
  none failed." The left column's row (#3179) follows it too: passed and failed under votes; officials against, same
  side and in all under Officials vs. public, each with the map's swatch only beside a count it draws.
- **The county card shows the evidence.** Under votes: the vote's outcome and tally (or "no tally heard"), the item, the
  mover where a name was heard (a bare speaker label is not served), and our meeting page at the second of the vote.
  Under Officials vs. public: the public's and the officials' quotes from the divergent meetings, each labelled.
- **API.** `question-readings` areas and totals carry `votes_passed` and `votes_failed` under every question (no longer
  only `all`), `divergent_meetings`, `same_side_meetings` and `both_sided_meetings`, and per area `votes` (at most 10) and
  `divergence_quotes` (at most 5). No new mart: the API reads the served `meeting_reading_vote` and
  `meeting_reading_side` with the same read meetings `topic_place_reading` counts.

Alabama, data centers, 2026-12-11 (local warehouse): Public comments colours 3 counties; Official votes colours 8
counties (11 votes passed, none failed, 1 put off in Birmingham); Officials vs. public colours 1 county (Jefferson: 2
meetings where both took a side, the same side in 1, against the public in none); Survey is not offered (no measure).

Locations layer (#2792): with Data center locations on, a drilled state draws its counties in one plain colour
(`LOCATIONS_COUNTY_FILL`, the same grey as the meetings ramp's plain row) under the sites, never the comment colours. The
key names every mark drawn, the numbered group circle included (`CLUSTER_KEY`, shown only when sites are grouped). The three
statuses differ by shape and outline, not by new hues. Where the card's count (`/api/data-centers/sites`) is higher than the
sites drawn (`/site-points`), one line under the map says how many aren't shown on the map (no map point, or not published); with either count missing it says
nothing. National state circles that touch are moved apart (`spreadBubbles`).
