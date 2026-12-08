---
title: "Numbers card rows: each opens the list it counts; sites switch the map's layer"
description: "Each what-happens-next row links to the list it counts, Data center sites switches the map beside it to its locations layer, and a 0 or dash row is not a link."
tags: [maps, data-stories, home]
---

# Numbers card rows link to what they count (#2594)

- Each what-happens-next row, in the drilled map's numbers card and in the strip under the story, now opens the list it counts, on the story at the same place:
  - **Meetings:** the meetings list (the Data Center Story's Meetings screen; a topic story's What was said).
  - **Votes:** the What happened screen.
  - **Coming up:** the Coming up screen. **State bills:** a topic story's State bills screen; the Data Center Story lists its open bills on Coming up.
  - **Ballot measures:** a topic story's Voters decided screen. The Data Center Story has no ballot list, so its row is not a link.
  - **News:** the Overview's "In the news" block.
- **Data center sites** (and **Cameras**) switch the map beside it to its locations layer, with no page change. On a drilled state, clicking a site brings the camera in on it.
- A row whose count is 0 or "—" is plain text, not a link.
- **Meetings count:** the Data Center Story's Meetings screen counted the wider set of data-center mentions (Alabama: 91), while the home card, the map title and the caption count the meetings in the topic's record (89). The Meetings screen now counts the same meetings as the caption, so the row and the page it opens agree.
- Issue: [#2594](https://github.com/getcommunityone/open-navigator/issues/2594).
