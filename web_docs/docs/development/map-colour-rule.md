---
id: map-colour-rule
title: Map colour rule
description: What teal and red mean on the topic maps, the per-proposition direction table, and proportional squares.
sidebar_label: Map colour rule
---

# Map colour rule (#2134)

## One rule: colour by what the action means for the problem

On every v4 topic map (national, state, county) teal means the meetings backed the **supportive** side and red means they
backed the **restrictive** side. The direction is decided by what the action does to the topic's problem, not by its
verb: "adding evacuations" or "adopting camping rules" is a restriction.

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
| `data-centers.p1-approve-project` | teal (support) | allows the named data center project | set |
| `data-centers.p2-siting` | teal (support) | allows a data center at the proposed place | set |
| `data-centers.p3-mitigation` | red (restrict) | water, power or utility-rate requirements are conditions on the data center | set |
| `license-plate-readers.p1-procure` | teal (support) | buying, renewing or expanding readers allows the technology | proposed, owner to confirm |
| `license-plate-readers.p2-limits` | red (restrict) | retention and sharing limits restrict how reader data is used | proposed, owner to confirm |
| `license-plate-readers.p3-remove` | red (restrict) | removing readers takes the technology away | proposed, owner to confirm |
| `short-term-rentals.p1-permit` | teal (support) | approving a permit allows a short-term rental | proposed, owner to confirm |
| `short-term-rentals.p2-operating-rules` | red (restrict) | tighter operating rules restrict rentals | proposed, owner to confirm |
| `short-term-rentals.p3-moratorium-cap` | red (restrict) | a moratorium or cap restricts how many rentals there can be | proposed, owner to confirm |
| `traffic-safety.p1-install-measure` | teal (support) | installs a crosswalk, signal, sign or calming measure that adds safety | proposed, owner to confirm |
| `traffic-safety.p2-lower-speed-limit` | red (restrict) | a lower speed limit restricts how fast drivers may go | proposed, owner to confirm |
| `traffic-safety.p3-safety-plan` | teal (support) | adopting a safety plan adds a safety program | proposed, owner to confirm |
| `traffic-safety.p4-location-design` | teal (support) | approving the location or design lets a safety measure go ahead | proposed, owner to confirm |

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
