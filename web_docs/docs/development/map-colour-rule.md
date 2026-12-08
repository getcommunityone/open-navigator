---
id: map-colour-rule
title: Map colour rule
description: What teal and red mean on the topic maps, the per-proposition direction table, and proportional squares.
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

## Proportional squares

An area is no longer 100% one colour. A publishable area (state or county) with at least five meetings that took a position
splits its squares by share of for and against (and no-side, only when "Exclude neutral" is off), by largest remainder, so
6 for and 4 against over 50 squares is 30 and 20. A side with meetings gets at least one square when there are enough.
The split is deterministic (`readingSquareSplit` in `readingKey.ts`, built on `boxSplit.ts`).

- Two to four meetings, all one side: one light colour, as before.
- Not publishable, or read but not validated: as before (plum or hatched "not checked yet").
- Unread areas, and areas with no clear side while neutral is excluded: grey by meetings, as before.
