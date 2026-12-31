---
title: The How it works pages, and what replaced them
description: The reader guides at /how-it-works were taken off the site on December 30, 2026. Our mission took their place, and the technical parts moved beside the Terms.
sidebar_label: How it works pages (retired)
---

# The How it works pages, and what replaced them

Nine guides about the site lived at `/how-it-works` from December 16, 2026
([#4239](https://github.com/getcommunityone/open-navigator/issues/4239)). The owner took them off on December 30, 2026
([#5845](https://github.com/getcommunityone/open-navigator/issues/5845)): none of the three design prototypes has them, the
site should lead with our mission, and regular readers don't want to read about how we use AI.

| Old address | Opens now |
|---|---|
| `/how-it-works`, `/how-it-works/questions` | `/about`, Our mission |
| `/how-it-works/data-stories` | `/stories` |
| `/how-it-works/your-town` | `/your-town` |
| `/how-it-works/search` | `/search` |
| `ai`, `sources`, `counting`, `coverage`, `editorial-standards` | [How we use AI and public records](../legal/how-we-use-ai-and-records.md) |

The redirects are in `web_app/src/pages/HowItWorksMoved.tsx`.

## Our mission

`/about` opens with the mission, in the layout the prototypes share (ChatGPT V27, Gemini v2.12, Claude version 71): the
mission, Start exploring and the strategic plan, then three short facts. How to help, sponsors, who we are and Donate follow.
"Our mission" is in the account menu, the footer and the strip under Home's header.

## Rules that stay

- **Methods stay off the main site.** AI, counting rules and coverage go on the technical page or behind the ⓘ beside a
  claim. The one exception is the short line under AI-written summaries, which says they can be wrong.
- The technical page says only what the site does today, or a rule already written down.
- Where it gives a number from a rule (5 residents, 30%, 20 recorded meetings), `HowItWorksMoved.test.tsx` checks it against
  the constant the code uses. Change both together.
