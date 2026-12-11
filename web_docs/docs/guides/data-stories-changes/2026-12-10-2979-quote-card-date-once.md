---
title: Quote card shows the meeting date once
description: When a meeting's title already holds its date, the quote card no longer repeats that date after the place.
---

# Quote card shows the meeting date once

Issue [#2979](https://github.com/getcommunityone/open-navigator/issues/2979).

The map quote card's meeting line repeated the date when the meeting's title already had it, for example "Tuscaloosa Projects Committee Meeting - Apr 21, 2026 · Apr 21, 2026" on the Tuscaloosa County card of the Alabama data centers map.

Now, wherever the card shows the meeting's title, it leaves the date off the line when the title already holds that same date, written as "Apr 21, 2026", "April 21st, 2026", "21 April 2026", "4/21/2026", "04-21-26" or "2026-04-21". A title without the date, or with a different date, keeps the date as before. A card that doesn't show the title keeps the date too. The rule is `titleHasDate` and `dateBesideTitle` in `web_app/src/components/stance/quoteCardUtils.ts`, with tests. No API change.
