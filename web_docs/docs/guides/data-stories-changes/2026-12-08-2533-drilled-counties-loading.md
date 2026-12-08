---
title: "Drilled map: counties show while their readings load"
description: "After a drill, the county outlines show at once in a light slate, never the state's colour; a failed load says so with a retry."
tags: [maps, data-stories]
---

# Drilled map: counties show while their readings load (#2533)

- After you drill into a state, or move to a neighbouring one, its county outlines show at once, in a light slate, while their readings load. Before, the counties stayed hidden and the whole state was painted in its national colour until the readings answered (Indiana took 4.6 s), and for good if they never did.
- When the readings answer, each county takes its own reading or the grey of Unknown, as before.
- If the readings fail to load, the map says "County readings didn't load." with a Retry link.
