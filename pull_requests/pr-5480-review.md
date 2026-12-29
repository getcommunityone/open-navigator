---
pr: 5480
branch: feat/5475-save-follow-vote-row
title: "feat(web_app): Save, Follow and the vote in one row on Reels and Home cards, with a saved list (#5475)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: read-only reviewer subagent (Sonnet), findings verified and fixed by the coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(web_app): Save, Follow and the vote in one row on Reels and Home cards, with a saved list (#5475)

## Summary
A screen change with no API or table. Reels gets one row above the video with the outcome and its vote, Save and
Follow {town}. Home feed cards get the outcome and Save in one row above the picture. Save keeps a decision on the
reader's own device (local storage key `saved-decisions`), and a Saved decisions section of Settings lists them without an
account. Every star and Save button on the site reads one helper, `web_app/src/lib/savedDecisions.ts`.

## Scope of Change
- New: `web_app/src/lib/savedDecisions.ts`, `web_app/src/components/SaveDecisionButton.tsx`,
  `web_app/src/components/settings/SavedDecisions.tsx`, and their tests (`savedDecisions.test.ts`,
  `SaveDecisionButton.test.tsx`, `Settings.saved.test.tsx`).
- Changed: `ReelStage.tsx`, `ReelsPage.tsx`, `utils/reels.ts` (the empty Following tab's words), `feed/FeedPostCard.tsx`,
  `feed/posts.ts`, `DecisionCardList.tsx`, `StoryLenses.tsx` (the carousel's star), `Settings.tsx`, `SiteHeader.tsx`.
- Docs: new `web_docs/docs/development/saved-decisions.md`; `reels-design.md` Controls.
- Pictures: `pull_requests/assets/5480/`.

## CI Status
See the PR checks on the head commit. Merge waits for Frontend Build, Documentation Build, Backend Tests and API Types to be
green or skipped.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The saved list shows only the words the card showed; test records are stand-ins and stay in tests.
- Personal data: a save never leaves the device. Save does not go through the page's `reels.action` span, and there is no
  request, GA call or log on save (checked in the diff and in a browser: local storage holds exactly `id`, `headline`,
  `place`, `date`, `saved_at`). A test proves an extra field passed in is not stored.
- Destructive changes: none.

## Strengths
- One store with a stable snapshot: the same stored text gives the same list object, so the hook cannot loop, including
  when the browser refuses storage.
- The saved list opens for a signed-out reader, which is what "No account needed" promises.
- Each row of the saved list opens our own `/decisions/:id` page.

## Findings

### Fixed in this PR after review (`fix(web_app): one saved list for every star…`)
1. **The star's tooltip said "Saved to Following"** (`StoryLenses.tsx`). It now says "Saved". (Should-fix.)
2. **The star on a town page's card rows kept its state only in the page's memory** (`LensCarousel`). It now saves to the
   same list, through `cardEntry()`. (Should-fix; the issue named only `DecisionCardList`.)
3. **Missing tests.** Added: the star is on for a decision saved elsewhere; the saved section for a signed-out and a
   signed-in reader, and the sign-in request still shown for the account sections; the account menu's link. (Should-fix.)
4. **A second press of Follow could send a second request** before the first came back. It now sends nothing more.
   (Nit; the API kept one row either way.)
5. **"Following" could linger after sign-out** if the page stayed mounted. It is now shown only to a signed-in reader.
   (Nit.)

### Nits (not fixed)
- After a follow succeeds, the Follow button is replaced by the words "Following {town}", so a keyboard reader's focus
  probably moves to the page. Not tried with a keyboard.
- "Following {town}" after a follow that succeeds, and the notice after one that fails, have no test: the page's tests
  draw without a DOM, so state after a request can't be read. The code path was read by the reviewer and found right.
- The star on a meeting card (one that opens a meeting, not a decision) still lasts for the visit only. The docs say so.
- `web_app/src/components/reels/reelTopics.ts` is unused and still in the tree: this session's guard does not let an
  agent remove a project file. Noted on #5475.

### Out of scope, logged
- Follow {town} on a Home card needs `jurisdiction_id` on `GET /api/meetings` items: #5479.

## Repo-Rule Compliance
- Issue first: #5475 with the four parts and `Story: CORE-4.2`; a dated note records what was built differently from the
  first text. PR says `Closes #5475`; branch `feat/5475-save-follow-vote-row`.
- UX, simple first: one row, three things. The round check under the clip was replaced, not added to.
- Tiles and headlines open our own pages: the saved list links to `/decisions/:id`.
- Our users' data: nothing collected; the page says where the list is kept.
- Neutral words: "Save", "Saved", "Follow", "Following", "Remove".
- Docs with the change: `saved-decisions.md` (new), `reels-design.md`.

## Test Coverage
- After the review fixes: `savedDecisions.test.ts`, `SaveDecisionButton.test.tsx`, `Settings.saved.test.tsx`,
  `Settings.admin.test.tsx`, `ReelsPage.actions.test.tsx`, `ReelsPage.test.tsx`, `DecisionCardList.test.tsx`,
  `SiteHeader.admin.test.ts`: 8 files, 55 tests passed. Before them, with the feed, Home order and route tests: 13 files,
  90 passed.
- Type check on the changed files: clean. eslint: no errors.
- Browser at 390 by 844, signed out: Save on and off on Reels, the status line and its link, the stored entry, Follow on a
  clip with a town (sign-in prompt, same clip), no Follow on a clip without one, the saved list after a reload, the Home
  card's row above the picture. No sideways scroll, no console errors.
- Not checked: a real phone; a signed-in follow in a browser; the star on a town page in a browser (covered by a render
  test).

## Verdict
**approve-with-nits.** Nothing blocking. Merge when the required checks are green.
