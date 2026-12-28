---
pr: 5488
branch: feat/5487-home-reels-row-phone
title: "feat(home): show meeting clips under the headline on a phone, with a link to all Reels (#5487)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: an independent read-only reviewer (Claude Sonnet) against the rubric, then the author's own read (Claude Fable 5.2) after its findings were fixed; the automated scan ran first
verdict: approve-with-nits
---

# PR Review: feat(home): show meeting clips under the headline on a phone, with a link to all Reels (#5487)

## Summary
All three prototypes show a row of meeting clips right under the headline on a phone. Home showed clips only at 1200
pixels and wider. Now, below 1200 pixels, Home has one row of clips under the band ("Watch Reels", "See all (N)", up to
eight clips that scroll sideways). From 1200 pixels the card in the right column stays and gets the same link. Both read
one request.

## Scope of Change
- `web_app/src/components/reels/ReelsStrip.tsx`: two layouts, `ReelsStripView`, `stripQuery`, `reelsAllLabel`,
  `clipOutcome`.
- `web_app/src/pages/HomeV9.tsx`: the row under the band; the card says `layout="column"`.
- `web_app/src/utils/reels.ts`, `web_app/src/pages/ReelsPage.tsx`: `shownReels`, so a linked clip plays even if it was
  skipped earlier.
- Tests: `ReelsStrip.test.tsx` (new), `reels.test.ts`, `HomeV9.sectionOrder.test.ts`.
- Docs: `top-navigation-decision.md`, `site-navigation.md`. Pictures: `pull_requests/assets/5488/`.

## CI Status
See the PR checks on the head commit. Frontend Build, Documentation Build and API Types must be green; Backend Tests
skips (no Python change).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. N is `total` from `GET /api/reels`; an outcome, a vote or a place the record lacks is left out.
  The test values are in the test files only.
- Our numbers match: the count is shown in two places (row and card) from one answer. The reviewer found no other place
  in `web_app/src` that shows a clip count. A clip's "Approved 4–0" matched the same clip on Reels in the browser.
- Personal data: none added. The headlines, places and pictures are the ones `/api/reels` and the Reels page already
  serve.
- Neutrality: outcomes are the record's own words in a plain white label, the same for every outcome.
- Content safety: no new feed. The row reads the same served list as Reels.
- Destructive changes: none.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟠 Should fix (found by the independent reviewer, all fixed in this PR)
1. **A clip's focus ring was cut off** by the scrolling list. Fixed: the list has 4 pixels of padding on every side
   (measured in the browser) and matching scroll padding.
2. **The wide card showed a national count with no scope label.** Fixed: it shows "Clips from local meetings ·
   National", as the row does, and a test checks it.
3. **A test that couldn't fail** (`toContain('hidden')`). Fixed: it matches the section's own class.
4. **The wrapper was untested.** Fixed: tests cover the request (`limit: 8`), both layouts drawn from one answer with its
   total, an answer with no playable clip, and the wait state.

Also taken from its nits:
- A clip skipped earlier in the visit opened a different clip when tapped in the row. Fixed with `shownReels`, tested.
- The row appeared after loading and pushed the feed down. Fixed: the row holds its room while the clips load.

### 🟠 Found by CI, fixed
- **Frontend Build failed** on `src/styles/noAllCaps.test.ts` (#2456: no text forced into capitals). The place name over
  a clip was styled in capitals. Fixed: it is in sentence case. The eight tests that scan the whole source tree now pass
  locally (24 tests).

### 🟡 Nits
- `home-reels-all` is in the page twice (one drawing is hidden at any width), so a browser check must look inside the
  row or the card.
- On a desktop window narrower than 1200 pixels the row shows a thin scroll bar. A phone shows none.
- On a phone the feed now starts about 320 pixels lower. The prototypes make the same trade; whether the place and
  topics cards should still come before the feed on a phone is a separate question.

## Checks run
- `npx vitest run` on 5 test files: 61 passed, 0 failed.
- `npx tsc -p` on the changed files: 0 errors. `npx eslint` on the changed files: 0 problems.
- Browser, local copy of this branch against the local API: at 390 by 844 the row is 320 pixels tall with 8 clips, "See
  all (2,325)" is 44 pixels tall, headlines keep to two lines, and the page doesn't scroll sideways. A clip opened
  `/reels?reel=<its id>` with the same headline and vote. At 1000 by 800 the row shows five whole clips. At 1440 by 900
  only the card is drawn, with three clips, the link and the scope line.
- Not checked: a real phone; a count of the browser's requests; the e2e browser journeys (none names the strip).

## Verdict
approve-with-nits
