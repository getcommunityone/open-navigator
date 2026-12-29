---
pr: 5497
branch: fix/5496-back-returns-to-place
title: "fix(web_app): Back returns the reader to where they were on a page (#5496)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: fix(web_app): Back returns the reader to where they were on a page (#5496)

## Summary
The six judges of the prototypes asked that a reader "return to the same place in the feed". On `main`, a reader who
scrolls down Home's feed, opens a card and presses Back lands near the top of Home (3,480 pixels down before, 283 to 444
after, on a phone-sized screen). This PR makes Back, Forward and a reload return the reader to their place, on every
page. A link still opens a page at its top.

The independent reviewer found one blocking problem and seven should-fix problems in the first commit. All are fixed in
the second commit, which this review covers. The first commit is on this branch only; the merge is a squash, so only the
fixed code reaches `main`.

## Scope of Change
- `web_app/src/utils/scrollMemory.ts` (new): `scrollPlan`, `entryMemory` / `scrollMemory`, `holdPlace`, `scrollKeeper`.
- `web_app/src/components/ScrollToTop.tsx`: feeds `scrollKeeper`; sets `history.scrollRestoration` to `manual`. Mounted
  once (it was also in `App.tsx`).
- `web_app/src/hooks/useEntryState.ts` (new); `web_app/src/components/feed/Feed.tsx` uses it for "Show more".
- `web_app/src/pages/HomeV9.tsx`, `web_app/src/components/search/SearchSection.tsx`: their own scroll to a section
  gives way while a place is being held. `web_app/src/utils/searchSection.ts`: `keepsScroll` removed.
- `web_app/src/components/SiteHeader.tsx`: the logo and tabs no longer scroll a page the reader is leaving.
- Tests: `scrollMemory.test.ts`, `useEntryState.test.tsx`, `Feed.test.tsx`, `SearchSection.test.tsx`.
- Docs: `web_docs/docs/guides/site-navigation.md`, one line in `web_docs/docs/guides/data-stories.md`.
- No API, data or route change.

## CI Status
See the PR checks on the head commit. Frontend Build, Documentation Build, Backend Tests and API Types must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none in the code. See Blocking 1 for what the first commit would have written to the reader's own browser.
- Fabricated data: none. No number or text shown to a reader changes.
- Personal data: the browser tab's `sessionStorage` gets, per history entry, the router's key, the page's path, how far
  down the reader was, and the feed's count. No query string, no name, no place the reader chose, nothing sent to the
  server, gone when the tab closes. A path can name a record the reader opened (`/meetings/82144`), as the browser's own
  history does.
- Neutrality, content safety: no reader-facing words or third-party content change.
- Our numbers match, scope labels, own pages: not affected.
- Destructive changes: none.

## Findings

### 🔴 Blocking (found by the independent reviewer in the first commit, fixed in the second)
1. **A sign-in or unsubscribe token could have been written to `sessionStorage`.** The first commit named an entry by
   its key, path and query string. `/?token=…` (the OAuth return, and the unsubscribe and newsletter links) is on the
   address when the page is first drawn, before the code that strips it runs, so the token would have been kept in
   `c1:scroll` until the tab closed. Search words would have been kept too. Fixed: an entry is its key and path only;
   `ScrollToTop` never reads the query string, and tests check the stored text for a token address. This never reached
   `main` or a reader.

### 🟠 Should fix (all fixed in the second commit)
1. **Back to the list of stories no longer returned to the place.** The list was treated like a story, which lands
   itself; with the browser's own restore off, nothing did. Fixed: only `/stories/<story>` is left alone.
2. **A page that rewrites its own address ended the hold.** The header adds the reader's place to the address with a
   `replace` right after Back, which made a new entry and left the reader near the top. Fixed: a same-page `replace`
   carries the hold and the place to the new entry.
3. **The hold's own wait at the top was saved as the reader's place.** Forward and Back again before the page had loaded
   lost the place. Fixed: nothing is saved while a hold waits.
4. **"Show more" was forgotten after a search made from Home** (a new entry while the feed stays on screen). Fixed: the
   count is kept as it is drawn, for whichever entry it is drawn on.
5. **A reload with more than ten cards landed on other content**, because the place was kept and the count was not.
   Fixed: the count is kept in `sessionStorage` too.
6. **Back from a search result to Home's search went to the top of the search**, not the result. Fixed: a kept place wins
   over the section, and Home's and the search section's own scrolls give way while it is held.
7. **Key behaviour had no test.** Fixed: the logic moved out of the component into `scrollKeeper`, which is tested as a
   reader's journey (open a card and come back; a short page; an address rewrite; a scrollbar drag; what is stored).

### 🟡 Nits
- `ScrollToTop` itself (the effects and listeners) is checked by reading its source: the test tools here have no
  browser page. The browser checks below cover it by hand.
- A tap on the tab of the page the reader is on now always goes to its top. Before, it did so only some of the time.
- A scrollbar drag in the same 100 ms as late content arriving can be pulled back once.
- `/explore` scrolls itself to the top when it opens, which ends the hold: Back to it still lands at the top, as before.
- The maps page with `?county=` can scroll itself while the page is short (suspected, not checked).
- While the feed stays on screen its count goes with the reader from entry to entry; a link to Home that doesn't redraw
  the feed keeps the count.
- An entry's path stays in `sessionStorage` for up to 50 entries after the reader leaves it.

## Follow-ups logged
None. Nothing found here is left undone outside the nits.

## Checks run
- `npx vitest run` on 13 test files (6 for the changed code, 7 that scan the whole source tree): 107 passed, 0 failed.
- `npx tsc -p` on the changed files: 0 errors. `npx eslint` on the changed files: 0 problems.
- Browser, local copy of this branch against the local API, 390 by 844:
  - Fourth feed card (3,480 pixels down), open it, Back: 3,480 within 150 ms, the same card at the top. The same steps
    on `main`: 283 and 444 pixels down in two runs.
  - "Show more" (20 cards), open the fifteenth (10,360 pixels down), Back: 20 cards, 10,360, the same card. Reload: 20
    cards, 10,360.
  - A scroll right after Back with no key or touch, as a scrollbar drag makes: kept at 5,200, not pulled back.
  - "Latest meetings" pill at 1,500: stays at 1,500; Back and Forward return to each feed's own place.
  - Home's search (`/?q=zoning#search`): a typed address goes to the section. Open the third result (11,216 pixels
    down), Back: 11,216 within 600 ms and still there 8 seconds later. The query string is not in storage.
  - A story (`/stories/data-centers?screen=sites`) lands on its own screen (2,761) on a link and on Back.
  - From a meeting page 900 pixels down: the logo opens Home at the top, Back returns to 900; the Reels tab opens Reels
    at the top, Back returns to 900. On Maps 700 pixels down, a tap on the Maps tab goes to the top.
- 1440 by 900: sixth feed card, open its decision page, Back: the same card at the same spot (4,289).
- Not checked: a real phone; Safari and Firefox; the e2e browser journeys.

## Verdict
approve-with-nits
