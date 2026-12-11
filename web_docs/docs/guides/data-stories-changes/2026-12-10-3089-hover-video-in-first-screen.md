---
title: "Home hover card: the video in the first screen, numbers three to a line, a placeholder when there's no video"
description: "The home text column's numbers sit three to a line so the hover card's video is in view, and the card keeps its video box, saying 'No video', when a meeting has no recording."
tags: [maps, data-stories, home]
---

# Home hover card: the video in the first screen (#3089)

- On a desktop, the "What happens next" numbers in the home text column sit three to a line under their heading, instead of one per line. Every row stays: Coming up, Meetings, Votes, State bills, Ballot measures, News, and the sites row (#2630). The drilled map's place card keeps its single-column rows.
- That moves the hover card up about 120px. At 1440×860 the playing video now sits wholly inside the first screen; before, it began at 674px and was mostly below it.
- The hover card in the text column always keeps its video box. When the meeting has no recording, the box is light grey and says "No video of this meeting". A state with meetings but no quote says "No video to show". We never show a stand-in picture. The card keeps the same shape from tile to tile.
- Nothing is laid over the video or the map.
- Updates [Map quote card layout (#2609)](./2026-12-08-2609-quote-card-layout.md): a card without a video no longer falls back to the stacked layout in the text column.
- Issue: [#3089](https://github.com/getcommunityone/open-navigator/issues/3089).
