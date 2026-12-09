---
title: "Drilled map: two meeting KPIs above the map"
description: "A drilled state's title shows the state's meetings and the hovered (else the page's own) county's meetings side by side."
tags: [maps, data-stories, home]
---

# Drilled map: two meeting KPIs (#2665)

- Above a drilled state's map the one-line title ("89 meetings where data centers came up · Alabama") is two large numbers side by side: the state's meetings ("89 · meetings in Alabama") and a county's ("12 · in Tuscaloosa County").
- The county is the one hovered. With none hovered it is the page's own county. With neither, the number is "—" and the label says to point at a county.
- Both numbers are the map's own: the state's from the topic's state counts, the county's from the meetings of its places. A county with no meetings shows 0. While the places load the county shows "—", never a guess.
- "How to read this map" says whether the county numbers add up to the state total, or how many meetings have no county on record.
- The national map keeps its single count and the hovered state's count (#2592, #2619). Phone: the title stays for screen readers, as before.
