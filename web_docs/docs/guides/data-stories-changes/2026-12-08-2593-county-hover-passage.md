---
title: "Drilled map: hovering a county shows that county's own passage and video"
description: "Every county with a passage on the topic shows its own best passage with its video in the left column on hover, for every topic; a neighbouring state shows no card."
tags: [maps, data-stories, home]
---

# Drilled map: each county's own passage on hover (#2593, #2606)

- Hovering (or focusing with the keyboard) a county on a drilled state now asks for that county's own best passage and shows it, with its video cued to the moment, in the left column. It works for every topic, not only data centers. Before, a card showed only when one of the state's few preloaded passages happened to be in that county.
- The passage is the best of the top meetings of the county's places (the towns and the county the map placed in it, most meetings first, at most four): a meeting where the public took a side first, then one with a vote or a named person, then the newest. Speakers stay "First L." or "Speaker not named in the record".
- It is asked for after the pointer rests on the county for a moment, and kept for five minutes, so sweeping across the map does not ask for every county.
- A county with no passage shows no card; the numbers card stays.
- On a drilled map, a neighbouring state's shape no longer shows that state's quote card. Leaving the map returns the column to what it showed before.
- Issues: [#2593](https://github.com/getcommunityone/open-navigator/issues/2593), [#2606](https://github.com/getcommunityone/open-navigator/issues/2606).
