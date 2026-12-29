---
pr: 5506
branch: feat/5505-maps-tab-opens-map
title: "feat(web_app): the Maps tab opens the map, with Data stories one press away (#5505)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: the author's own read against the rubric (Claude Fable 5.2); the automated scan ran first. No second reader: the change is three links.
verdict: approve-with-nits
---

# PR Review: feat(web_app): the Maps tab opens the map, with Data stories one press away (#5505)

## Summary
Pressing **Maps** opened `/maps`, a page of cards, with the map one more press away. The owner asked on 26 December
2026 for "the map data explorer kept and called Maps" (`web_docs/docs/development/top-navigation-decision.md`, #5429),
and all three prototypes, as updated on 28 December 2026, open Maps straight on a map with a switch between local
government and community data. Our map explorer already does what those pages do, so this PR rebuilds nothing. It
changes where three links go:

- **Maps** in the header and the phone's bottom bar opens the map explorer.
- **Open Maps** on Home's Maps card opens the same page.
- A new **Data stories** link in the explorer's row of tabs opens `/maps`, which is unchanged.

## Scope of Change
- `web_app/src/components/SiteHeader.tsx`: `sectionHref('maps')` is `DATA_EXPLORER_ENTRY`.
- `web_app/src/components/feed/FeedRails.tsx`: `MapsCard` links to `DATA_EXPLORER_ENTRY` (`data-testid="feed-maps-link"`).
- `web_app/src/components/DataExplorerLayout.tsx`: the Data stories link (`data-testid="explorer-stories-link"`).
- Tests: `SiteHeader.test.tsx`, `FeedRails.test.tsx`, new `DataExplorerLayout.test.tsx`.
- Docs: `web_docs/docs/development/top-navigation-decision.md`, `web_docs/docs/guides/site-navigation.md`.

## CI Status
See the PR checks on the latest commit. Backend Tests skips: no Python changed.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. No number is added. Where the Census map files are missing the explorer already says "No
  map data available" and draws no figures.
- Personal data: none.
- Neutrality: no wording about legislation, candidates or religion. The explorer's topic maps were already served.
- Destructive data changes: none. `/maps` and every old link to it still work.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix
None.

### Checked, and fine
- **One address for "the map".** The tab, Home's card, the Maps page's "Map your state" and the account menu's item
  all use `DATA_EXPLORER_ENTRY`. No redirect step, so Back needs one press.
- **Real clicks in a local browser.** 1440 px: Home → Maps opens the map, with the Maps tab marked current; Data
  stories opens `/maps`, Maps tab still current; Back returns to the map, Back again to Home. 390 px: Maps in the
  bottom bar opens the map; the map starts 354 px down; the four tabs fit on one line; the page never scrolls
  sideways.
- **Nothing is orphaned.** `/maps` holds the story cards and the links to Compare communities, the decisions map,
  State bills by topic and All places. It is reached from the explorer's Data stories link and from the old
  addresses (`/#national`, `/#data-stories`, `/?story=`), which the tests of `homeSections` still cover.
- **A tap on Maps while on a drilled or topic map** goes to the start of Maps (the national income map). A tap on it
  from that start page scrolls to the top, as the other tabs do (#5496).
- **Tests.** The header test lists the four destinations and now expects the map for Maps, and that the phone bar has
  no link to `/maps`. The new layout test checks the link's address, its words, that it is never marked as the
  current view, and the order of the four tabs. 14 files, 82 passed, 0 failed; type check exit 0; ESLint exit 0.
- **Docs.** One line of the older section was extended with a dated pointer; nothing else was removed.

### Not checked
- A real phone, Safari, Firefox.
- The whole test suite and build: GitHub runs them.
- The local copy read the main checkout's generated Census files through a link that is not committed (a worktree
  has none).

## Nits
- The page Maps opens is titled "Explore community data", and `/maps` is still titled "Maps". A reader sees the Maps
  tab lit on both, so it holds together, but "Maps" for the explorer and "Data stories" for the cards page would say
  it better.
- The prototypes show the two kinds of map as a two-way switch (local government, community data). Ours are one list
  with topics first. A switch could come later if readers miss the Census measures under the topics.
- The explorer's tabs, the new link included, are 30 px tall on a phone. That was so before this PR.
- `/stories` and `/maps` both list data stories. One of them could become the only list.

## Verdict
approve-with-nits
