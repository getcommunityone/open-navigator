---
title: "National map: moving across a state's tiles moves through its quotes"
description: "A state's tiles, west to east, are divided among its quotes, so the video changes as the pointer crosses the state."
tags: [maps, data-stories, home]
---

# National map: a state's tiles walk through its quotes (#2610)

- On the national map each state is drawn as small tiles, and the map has up to three real quotes per state. A state's tiles are now divided among its quotes by position, west to east: the western tiles show the first quote, the middle the second, the eastern the third. Moving across the state changes the video; the same tile always shows the same quote.
- Before, a tile picked only among the quotes matching its colour band, so a state filled in one colour often showed one video on every tile.
- A state with one quote keeps it on every tile. Moving to another state shows that state's quote at once.
- The same pick applies wherever this tile map is used (the story pages' Overview map too).
- Issue: [#2610](https://github.com/getcommunityone/open-navigator/issues/2610).
