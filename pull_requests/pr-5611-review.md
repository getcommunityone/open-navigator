---
pr: 5611
branch: feat/5589-reels-choice-stays
title: "feat(reels): a topic, town, state or search stays on until the reader clears it"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: e572ee54b394d833205c917ddc2f8245298e777f
verdict: approve-with-nits
---

# PR Review: Reels keeps the reader's choice

## Summary

A reader can stay with one topic, town, state, meeting or search on Reels until they clear it, as in the mockups.

| Play all of a topic (computer) | Search reels (phone) | One state chosen (phone) |
|---|---|---|
| ![Topic map with Play all 411](assets/5611/play-all-computer.png) | ![search results](assets/5611/search-phone.png) | ![Alabama, 505 clips](assets/5611/one-state-phone.png) |

## Scope of Change

`GET /api/reels` gains `state`, `meeting` and `q`. On the page: the choice bar, Play all, pressable states with a menu, the search, two
keys, tests and one docs page.

## CI Status

All required checks passed on the commit before this file. They run again on the commit that adds it.

## Findings

### 🔴 Blocking (Critical)

None left. The independent reviewer found one and fixed it: choosing your town on Reels opened the whole state's clips.

### 🟡 Should fix (Important)

None left. Four were found and fixed, with tests: a state's link replaced the reader's own town in the header; a search on a common word took
2 to 8 seconds and now usually takes about one; closing the search lost the keyboard's place; and the clips near a reader's block were
dropped when the map or the search opened.

### 🔵 Nit (Minor)

- Words typed in the Reels search are lost after "Search the whole site" and Back.
- A link to a place with no clips shows "0 clips" with only Clear to go on.
- The Topic map says "106 moments" beside "Play all 106", and the bar says "clips".
- The keyboard, focus and Back were checked in a browser by script, because the repository has no page-level browser tests for them.

## Neutrality, privacy and content safety

- The search reads only the words the site serves. A test searches a surname we shorten and an address we take out and finds nothing; 150 more
  hidden words tried on local clips found nothing either.
- The words a reader searched are left out of the route's own log line. The site's request traces still keep every address in full, for this and
  every other search; that is older than this change.
- Results pass the same unsafe-words filter as the feed.

## Verification

- 18 topics, 15 places and 7 states gave the same count as the Topic map, with 0 differences. All 527 meetings with two or more clips match too.
- 245 API tests and 380 web tests passed after merging `main`; types are clean.
- Used in a browser at 320, 390, 768 and 1440 px: no sideways scroll, no page errors.
- Not checked on real data: the clips near a Census block, because the local table gets that column from its nightly job.
