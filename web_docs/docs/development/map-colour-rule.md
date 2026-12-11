---
id: map-colour-rule
title: Map colour rule
description: What teal and red mean on the topic maps, the per-proposition direction table, All questions merged by colour, and proportional squares.
sidebar_label: Map colour rule
---

# Map colour rule (#2134)

## One rule: colour by what the action means for the problem

On every v4 topic map (national, state, county) teal (green) means the meetings backed the side that **protects
residents, neighbours and vulnerable people**, and red means they backed the side that **favours developers and outside
operators, enforcement or surveillance**. The owner's words (December 6, 2026): "green is pro homeless, green is anti
developer". The direction is decided by what the action means for the people the topic is about, not by its verb:
"adding evacuations" or "adopting camping rules" is red.

**Data centers are the exception the owner set:** against a data center is red (December 6, 2026, #2167), the same as on
the speaker maps, so approving a project or its site is teal.

- A proposition whose action is **support** draws "for" teal and "against" red.
- A proposition whose action is a **restriction** draws "for" red and "against" teal. The key keeps its words
  ("For: clear or close a specific encampment") and only the swatch moves.
- A proposition not in the table keeps the original meaning (for is teal).

The table lives in `web_app/src/utils/propositionColor.ts`. It is set by hand and never inferred from wording. The map
learns the proposition from the `proposition` slug the positions and places APIs return.

## Direction table

| Proposition | For is drawn | Reason | Status |
|---|---|---|---|
| `homelessness-and-shelters.p1-continue-existing` | teal (support) | keeps shelter, housing and services running for people experiencing homelessness | set |
| `homelessness-and-shelters.p2-add-new-capacity` | teal (support) | adds shelter, housing or service capacity for people experiencing homelessness | set |
| `homelessness-and-shelters.p3-camping-rules` | red (restrict) | camping rules limit where people can stay, even when worded as "adopt" or "tighten" | set |
| `homelessness-and-shelters.p4-clear-encampment` | red (restrict) | clearing an encampment removes people from a site, even when worded as an action to take | set |
| `homelessness-and-shelters.p5-site` | teal (support) | approving a shelter, service or housing site adds help for people experiencing homelessness | set |
| `homeless-encampments.p1-camping-rules` | red (restrict) | camping rules limit where people can stay, even when worded as "adopt" or "tighten" | set |
| `homeless-encampments.p2-clear-encampment` | red (restrict) | clearing an encampment removes people from a site, even when worded as an action to take | set |
| `homeless-encampments.p3-site` | teal (support) | approving a shelter, service or housing site adds help for people experiencing homelessness | set |
| `data-centers.p1-approve-project` | teal (support) | against a data center is red (owner), so approving the project draws teal | set (owner, 2026-12-06, #2167) |
| `data-centers.p2-siting` | teal (support) | against a data center is red (owner), so approving the proposed site draws teal | set (owner, 2026-12-06, #2167) |
| `data-centers.p3-mitigation` | red (restrict) | water, power or utility-rate requirements are conditions on the data center | set (owner, 2026-12-06, #2167) |
| `license-plate-readers.p1-procure` | red (restrict) | buying, renewing or expanding readers adds surveillance of residents | set (owner's rule, 2026-12-06) |
| `license-plate-readers.p2-limits` | teal (support) | retention and sharing limits protect residents' data | set (owner's rule, 2026-12-06) |
| `license-plate-readers.p3-remove` | teal (support) | removing readers ends the surveillance | set (owner's rule, 2026-12-06) |
| `short-term-rentals.p1-permit` | red (restrict) | a permit sides with the rental operator over neighbours and long-term housing | set (owner's rule, 2026-12-06) |
| `short-term-rentals.p2-operating-rules` | teal (support) | operating rules protect neighbours | set (owner's rule, 2026-12-06) |
| `short-term-rentals.p3-moratorium-cap` | teal (support) | a moratorium or cap protects neighbourhoods and long-term housing | set (owner's rule, 2026-12-06) |
| `traffic-safety.p1-install-measure` | teal (support) | a crosswalk, signal, sign or calming measure protects people on the street | set (owner's rule, 2026-12-06) |
| `traffic-safety.p2-lower-speed-limit` | teal (support) | a lower speed limit protects pedestrians, cyclists and neighbours | set (owner's rule, 2026-12-06) |
| `traffic-safety.p3-safety-plan` | teal (support) | a safety plan protects people on the street | set (owner's rule, 2026-12-06) |
| `traffic-safety.p4-location-design` | teal (support) | approving the location or design lets a safety measure go ahead | set (owner's rule, 2026-12-06) |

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
  on a `support` question for = teal and against = red, on a `restrict` question the other way round. Per meeting and
  axis, a meeting with only teal-side readings counts teal, one with only red-side readings counts red, and one with both
  counts split. Silent and thin readings follow the usual rules. Example: a data center meeting for the project (p1,
  support: teal) and for water conditions on it (p3, restrict: red) is split, not two meetings and not a cancel-out.
- **The card and hover words follow the legend (#2944, 2026-12-09).** Under All questions the counts are colour sides, and
  teal can mean against the topic (on plate readers teal is "Backed limits on readers or removing them"). So the card's
  Public and Officials rows and the county hover line name each count in the legend's short words (`tealShort`,
  `redShort` in `web_app/src/utils/allQuestionsWords.ts`): "6 backed limits · 0 backed buying", never "6 for". With one
  question picked they keep "for" and "against" that question.
- **API.** `proposition=all` is a reserved value on `/api/topics/{id}/state-map`, `/places`, `/divergence`, `/meetings`,
  `/api/topics/{topic}/positions` and the caption facts; `/default-proposition` answers `all` with
  `default_reason: all_questions`. In an `all` response, `proposition` is `"all"` and for / against mean teal side / red
  side. `all` on a topic without a full direction table is a 422. The direction table is mirrored in
  `api/topic_readings.py` (`PROPOSITION_DIRECTION`), and a test checks it equals `propositionColor.ts`.
- **Publish gate.** A place, county or state is coloured under All questions where it passes the publish rule (floor and
  validation) on at least one of the topic's questions for the side's axis. The merged reading has at least as many
  meetings as any one question, so the floor still holds. County and state counts are rolled up from the readings (the
  summary marts are per question), with the marts' own county placement (a county by its geoid, a city or town by
  `jurisdiction_county_crosswalk`, nothing else placed).
- **Key words.** The key says what teal and red backed across the questions, never "for" or "against" one question that
  isn't chosen. The words are fixed per topic in `web_app/src/utils/allQuestionsWords.ts` (data centers: teal "Backed data
  center projects or sites", red "Opposed them or asked for conditions").
- **The map card names the question.** With one question chosen, the card says "Question: ..." so its counts are read
  for that question.
- **The title carries the count** (owner: "The number for meetings should be larger"): "**2,493** meetings where data
  centers came up nationwide", "**89** meetings where data centers came up · Alabama", with the number in large type.
  Hovering a state on the national map switches the number and place to that state's. It is the same number as the
  card's Meetings row: since #2592 every v4 topic's caption facts count meetings as the map does (`topic_meeting_year`,
  the states' sum nationally), as data centers already did (#2077). No count: the title keeps its words.

## Proportional squares

An area is no longer 100% one colour. A publishable area (state or county) with at least five meetings that took a position
splits its squares by share of for and against (and no-side, only when "Exclude neutral" is off), by largest remainder, so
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
places, whether a state's circle on the national map or a cluster of nearby places on a state's map, is one solid navy
circle (`CLUSTER_FILL`, `#1E3A8A` since #3101; slate `#354F52` before) with a white ring, a shadow and the number in white. The national circles used to be
teal (`#2A9D8F`), which read as "for" (owner, 2026-12-09).

## Site marks differ by shape, not only colour (#2845, 9 Dec 2026)

Data center sites keep the slate site ink, and their status is told by shape: a square for an operating site with a
matched building, a diamond for one without, a triangle for under construction, an outline diamond for planned. A reader
who can't tell the two slate greens apart still reads every status. Still no teal or red on a locations layer.

**Changed 9 Dec 2026 (#2902):** the marks also differ by colour. Operating with a matched building is amber
(`BUILDING_INK` #B45309, shared with its building outline), operating without is slate (#354F52), under construction is
blue (`CONSTRUCTION_INK` #2563EB), and planned is white with a slate edge. A test keeps all four distinct and off the
for and against colours (`BOX_COLORS`).

## Locations layers are navy (#3101, 2026-12-10)

Owner, 2026-12-10, on the Seattle street map of data center sites: the slate bubbles and pins read as green, the map's
"for" colour, and the location colours should be "blue or something that would not confuse with green and red". So the
locations ink (`SITE_INK`, `CLUSTER_FILL`) is navy `#1E3A8A`: count bubbles at every level, the operating diamond, the
planned outline, the building dialog's pin, the plate-reader cameras and the health center layer (which was teal
`#0F766E`). Under construction moved from blue to purple (`CONSTRUCTION_INK` `#7C3AED`) so two blues are not drawn side
by side; it stays a triangle. Amber (building mapped, shelters) and the job center blue are unchanged. A test keeps every
locations ink out of the green-to-teal hues (about 75° to 200°). Slate stays the colour of controls and buttons, which are
not map marks.

## Counties with no side shade by their meetings (#2952, 2026-12-09)

Owner, 2026-12-09, on Alabama data centers (140 meetings in 20 counties, sides in 3): "a map where 95% of our meetings
have nothing is worthless." Before this, a drilled state with any sided county painted every other county one grey,
whether it had 38 meetings or none, so a few sides hid the rest. The meetings shading of #2916 applied only when no
county anywhere had a side.

Now on a drilled state's Comments map (home and story), each county shows one thing:

1. **Teal or red** where its own meetings took a side, as set out above.
2. **Else a blue ramp by its real meetings on the topic**, scaled to the busiest such county in the state. This includes
   a county with a reading where no side leads. The ramp is `NO_SIDE_RAMP`
   (`web_app/src/components/home/shapeMeasure.ts`), built from the house light blue `#7FA6D6`, so it never reads as
   the stance teal or red.
3. **Else the plain base:** no meetings found.

The key names the ramp with its range ("Meetings on data centers, no side taken: 1 to 38") in place of the grey
"Unknown" row (`withNoSideMeetings`, `meetingsNoSideKey`). With no side anywhere, the #2916 view is unchanged.
