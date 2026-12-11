---
title: "Map quote card: the full quote under the video, prefixed by the speaker"
description: "In the text column, the map's quote card puts the video and its details side by side and the whole passage below, led by the speaker."
tags: [maps, data-stories, home]
---

# Map quote card: video and details side by side, the full quote below (#2609)

- When the map's hover card sits in the text column on a desktop (the home page's slot under Start, or a story screen's), it is laid out in two parts:
  - **Top row:** the video on the left; on its right the place and count line ("Mississippi · 119 meetings"), the meeting, place and date, and the drill link.
  - **Below, at full width:** the quote, led by the speaker as the record names them ("Rob D.:", or "Speaker not named in the record:"), at body size in the page's own type. The whole passage the API serves is shown, with no ellipsis added by the card.
- A card under the map (no column) and phones keep the stacked layout. In the text column, a card without a video keeps the side-by-side layout (since #3089), with a "No video" box where the video would be.
- Speaker names follow the privacy rules: "First L." for residents, never more than the record gives.
- Issue: [#2609](https://github.com/getcommunityone/open-navigator/issues/2609).
