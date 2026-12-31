---
sidebar_position: 34
title: "Search: towns as you type, and results on All"
description: What a search box offers while the reader types, how results open, what Follow says, and what a search with no results offers next (#5568).
---

# Search: towns as you type, and results on All

Written 29 December 2026 for [#5568](https://github.com/getcommunityone/open-navigator/issues/5568).

## Towns as you type

The header's box, home's box and the search page's box share one list of suggestions (`useSearchSuggestions.ts`), so a town
comes up in all three.

- **A name:** from two letters, up to five places whose name starts with the words, under **Towns**, first in the list.
  Choosing one opens that town's page. "Auburn, A" keeps to the states that start with A, and "Nashville TN" is read as the
  name and the state. Each place says what and where it is ("City in Lee County, Alabama"), because many share a name.
- **What a place is called:** City, Town, Village or Borough as the Census lists it, Township outside New England, New York and
  Wisconsin, and Community for a place with no government of its own, such as Kendall, Florida.
- **Names as people type them:** accents, hyphens and apostrophes (a phone's curly one too) don't matter, and neither do short
  forms: "Saint Louis", "Ft Worth" and "Canon City" find their towns. A city merged with its county is found and shown by its
  everyday name: "Nashville, TN", not "Nashville (Metro Nashville and Davidson County)".
- **A missing or extra space** doesn't matter once the name has six letters: "mountainbrook" finds Mountain Brook, Alabama, and
  "south field" finds Southfield, Michigan. A place spelled exactly as typed comes first
  ([#5766](https://github.com/getcommunityone/open-navigator/issues/5766)).
- **A ZIP:** every town the ZIP covers, and "Outside a city, in [County]" for the rest of it. A ZIP we don't know offers
  none ([#5522](https://github.com/getcommunityone/open-navigator/pull/5522)).
- Towns are looked for in the whole country, whatever place the reader is in.
- The list comes from the existing routes: `/api/search?types=jurisdictions&name_starts=true` for names, `/api/lookup/zip/{zip}`
  for ZIPs. While typing, two kinds of row are left out: Census areas with no government of their own, and a second Census row
  that stands in for a government listed under the same name (Lexington, MA; Louisville, KY).
- The highlighted suggestion is remembered by what it does, not by its row, so a list that arrives late never changes what Enter
  opens.

**Order of places.** A whole name comes before a name that starts with the words, and that before a name that only holds them.
Equal matches put governments first, then the larger place. A township that shares its name with a city in the same state comes
right after the city, though it is often the larger of the two: "Nashville, IL" means the city. New England, New York and
Wisconsin have towns, not townships, so there size alone decides.

## Results open on All

`/search?q=…` opens on **All** (`type=all` says the same): three of each kind in its own card, with its count and **See all**.
Before this, it opened on Decisions. `type=` or `tab=` naming a kind opens that kind's list, so old links open what they did.
`type=ordinance` and the other kinds of law still belong to the Local laws list.

- **Towns lead** when the words are a place's whole name, its nickname or a ZIP. Otherwise decisions, meetings and topics lead.
- **One row of kinds** at every width, in place of the left menu.
- **The count beside a kind is the count of the list it opens.** Both come from the same count query with the same filters
  (`test_the_count_beside_every_kind_is_asked_for_exactly_as_its_list_asks`). A count that didn't come back shows "—".
  Nonprofit grants have no count for the whole country, so they show "—" there.
- **A picked kind opens straight away** (the header's list, `tab=` or `type=`), with its own list's total. Its list takes about
  a second; counting all 17 kinds can take several, and the row of kinds fills in when those counts arrive (`openView` in
  `searchTabState.ts`). Until then no number from the last search is shown.
- **The row of kinds stays in place while a list loads,** so the kind just pressed keeps the keyboard's focus, and the last
  list's rows and total never stand under another name.
- **A kind with no match** says so and shows what did match, instead of opening another list in its place.
- The line under the title says which place was searched, with one button to widen it.
- **Every row says why it is there:** the matching words are marked in the title, the place or the passage, and a town found by
  its ZIP says "In ZIP code …". A grant's long purpose is cut around the words that matched.
- A title opens our own page. An outside page is its own link that says what it is.

## Follow

A town and a topic in the results have a **Follow** button. Before it is pressed, a town's says "Turns on its weekly email"
and a topic's says "you'll get an alert when an agenda in a place you follow lists …". A Census area with no government, a row
that stands in for another place, a school district and a special district have none.

**Topics** in the results now start with the topics we follow on the site (`api/search_topics.py`), matched by name or by the
words they cover. The themes raised in single meetings come after them, with no Follow button.

## Nothing found

`NothingFound.tsx` says what was searched for and where, then offers, in this order: the same words in the whole country, the
state, each filter to take off, towns whose name starts with the words, the topics, and choosing a town.
