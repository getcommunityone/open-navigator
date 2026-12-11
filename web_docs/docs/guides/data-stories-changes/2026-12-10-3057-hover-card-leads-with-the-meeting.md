---
title: "Map hover card: the meeting leads, the speaker is a name or a role, the hover is quick"
description: "A map quote card leads with the meeting (place, meeting, date), never the state's totals; shows a role when the record has no name; moves between tiles without redrawing the map."
tags: [maps, data-stories, home]
---

# Map hover card leads with the meeting (#3057)

- A hover card that has a quote leads with that meeting: the place, the meeting and the date on one line, then who said it, then the quote. The state's meeting count stays in the numbers above the map and the line under it; it never headlines a quote card. A state or county with no quote keeps its totals card.
- Who said it, in the record's words: the name as served ("First L."), with the role after it; with no name, the role alone ("Resident", "Council member"). "Speaker not named in the record" appears only when the record gives neither. When a state has several quotes, one with a name is shown first, then one with a role.
- A county's card follows the pointer at once. The 800 ms hold that kept the last county's card up (#1715) is gone from entering a county, so a card never sits under another county's figures. Leaving the map still holds the card for a moment so the pointer can reach it.
- Moving between tiles of one state that show the same quote does not redraw the map. The recording is switched in place (YouTube player command) instead of loading a new player for each quote.
