---
pr: 5531
branch: feat/5525-reels-topic-map
title: "feat(reels): Topic map with Map, Officials, Topics and Timeline (#5525)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 4ca823f2904526665167d6862407e62ebf9b4ebd
verdict: approve-with-nits
---

# Review of PR 5531: the Topic map of Reels

An independent reviewer read the first commit and asked for changes. Each finding was checked against the code and the
local data, then fixed. This file says what was wrong and what the code does now.

## 🔴 Blocking, all fixed

1. **Wrong names shown as officials.** A name heard on two decisions counted as confirmed, but mishearings repeat: one county
   had several "mayors", and words that aren't names passed. Now a clip shows the office, and a person only when the
   office and the name both match one current official on the town's list, in the list's spelling. On the local data that
   leaves 2 named people (28 and 12 clips) and an office on 1,237 of 2,325 clips. The six meetings the reviewer listed
   name nobody now.
2. **Home addresses could pass.** "12 Broadway", "Twelve Elm Street" and "Unit 2, 12 Elm Street" got through, and so did an
   address beside "next to the school". Now an address with a house number needs a headline about a business or public
   building on that site, nothing that points next door or to a home, the site's privacy filter, and an address lookup
   that found it inside the town. Tests cover each case the reviewer tried. 53 clips keep a place (60 before); all 5
   pins stay.
3. **A resident could be listed as the official with the same surname.** The roster match no longer goes through
   `decision_people`, which accepts a bare surname. A speaker recorded without an office is never listed. The tests use the
   real name parsing, not a stand-in.

## 🟡 Should fix, all fixed

4. **Prev after a `?reel=` link** went to another clip. `playOrder` puts a chosen moment after the linked clip. Checked in the
   browser with the third clip of the list.
5. **The keyboard could leave the map** when the pressed row went away. The keys are read on the document, and choosing a
   town puts the focus on the map. Checked in the browser: Tab goes back in, Escape closes, the arrow keys don't move
   the clip underneath.
6. **"The record doesn't name who took part"** was sometimes untrue. It now says we couldn't confirm it.
7. **"Named in these clips"** claimed too much: the names come from the whole decision. It says "on these decisions".
8. **The design page** promised more than the code did. It describes the new rules and why the old one was dropped.

## Nits, not fixed

- The test that Back closes the map reads the page's source; the browser check covers the behaviour.
- A `?reel=` link opens its clip only when the clip is on the first page of the list, as before this change.
- The place names come from captions too, so a road's name can be misheard.

## Checks

- `pytest tests/test_api_reel_map_5525.py tests/test_api_reels_5432.py`: 71 passed. 91 web tests for the changed files and the
  guard tests passed. `tsc` on the changed files, `eslint` and `ruff` clean.
- Browser at 390 and 1440 px on the local data: Officials, All towns, Prev, keyboard; axe finds nothing.
- Totals agree: `GET /api/reels` and `GET /api/reels/overview` both 2,325.
- Neutrality: offices and who came up, never a vote or a side. The neutral line is on the map.
- Content safety: the same filter as `GET /api/reels`, with tests.
