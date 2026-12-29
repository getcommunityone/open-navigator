---
pr: 5481
branch: feat/5479-home-card-follow
title: "feat(web_app): Follow the town on a Home feed card (#5479)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: read-only reviewer subagent (Sonnet), findings verified and fixed by the coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(web_app): Follow the town on a Home feed card (#5479)

## Summary
`GET /api/meetings` gains two fields per item, `jurisdiction_id` and `jurisdiction_place_name`, and a Home feed card uses
them to show the site's own Follow button for the card's town, in the row with the vote and Save above the picture. The
id is the record's own and is served only when the place's row in `public.jurisdictions` agrees with the card's state and
name. No new path, parameter, table or column.

## Scope of Change
- API: `api/routes/meeting_browse.py` (the id in every leg of the list; `_vouch_places`, `_name_forms`, `_place_forms`).
- Web: `feed/FeedPostCard.tsx`, `feed/posts.ts`, `feed/Feed.tsx`, `FollowTargetButton.tsx` (`inRow`,
  `WEEKLY_EMAIL_SHORT`), `api/meetings.ts`, `lib/api.types.ts` (the two fields).
- Tests: new `tests/test_api_meetings_jurisdiction_id_5479.py` and `feed/FeedPostCard.test.tsx`; changed
  `tests/test_api_meetings_recent_unanalyzed.py`, `feed/Feed.test.tsx`, `feed/posts.test.ts`,
  `FollowTargetButton.test.tsx`, `SaveDecisionButton.test.tsx`.
- Docs: `web_docs/docs/development/saved-decisions.md`, `top-navigation-decision.md`.
- Pictures: `pull_requests/assets/5481/`.

## CI Status
See the PR checks on the head commit. Merge waits for Frontend Build, Documentation Build, Backend Tests and API Types to
be green or skipped.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. An id that can't be vouched is null, never a guess from a name; the names only take an id
  away. Test records are stand-ins and stay in tests.
- Personal data: none added. The fields name a government, not a person. A follow is still made only by a signed-in
  reader's own press.
- Destructive changes: none. The route reads `public` only.

## Strengths
- The lists are unchanged: against `main`'s API on the local warehouse, 13 requests returned the same items in the same
  order once the two new fields were set aside.
- One query per page for the check, by id, and the list is still served (with no ids) if that query fails.
- A card asks the server nothing: the reader's follows come from the page's one cached list.

## Findings

### Fixed in this PR after review (`fix(web_app): say Follow turns on the weekly email…`)
1. **Blocking: following from a card turned on a weekly email without saying so.** A new place follow sets
   `notify = true` (`api/routes/follows.py`), on the premise that the button told the reader first. The card had turned
   the button's email line off. In a card's row the button now shows "Turns on its weekly email" before the click, and
   the button is described by that line for screen readers. Tests: `FollowTargetButton.test.tsx`,
   `FeedPostCard.test.tsx`.
2. **A county's meeting linked to the city of the same name kept the city's id** ("Jackson County" matched "Jackson").
   "County" and "Township" are now part of a name; only a lower-case Census class word comes off ("Bedford town"), so
   "Kansas City" is never "Kansas". The card's government name is compared, and its city only when it names no
   government. Six cases in `test_another_government_of_the_same_name_is_not_served`. On the local warehouse the stricter
   check gave up no id that the first one served (the same counts on the seven requests run both times).
3. **The button's name could differ from the name in the reader's follow list.** `jurisdiction_place_name` is now the
   display name when the place has one, as `follows.py` lists a follow, and the display name counts when vouching.
4. **Right towns were dropped for spelling.** "St." and "Saint", a leading "City of", "County of X" and accents now
   agree. Ten cases in `test_the_same_place_under_another_wording_is_served`.
5. **On a wide card the sign-in prompt would have pushed Save and Follow to a new line.** Save and the button's parts
   are now items of the card's row itself. Checked in a browser at 1440 by 900: the same positions before and after.
6. **Test gaps.** Added: followed place ids reach the cards (`Feed.test.tsx`); the stand-in place table answers only for
   the ids asked.

### Nits (not fixed)
- While the reader's follow list is loading, or if it fails to load, a followed town's card reads "Follow" with the
  email line. Pressing it changes nothing: the API keeps the one row and leaves the email setting as it was.
- On a phone the Follow button and its email line sit on a second line, right-aligned under Save. It reads well, but a
  long town name pushes the email line to a third line.
- `ruff` reports three more `UP045` findings in the route (`Optional[X]`), the style its other 45 fields use.
- After following from a card, nothing on the card says the email is now on; the line before the click said it would
  be. Reels shows a notice. A notice here would need the page to own the follow, as Reels does.

### Out of scope, logged
- Meetings filed under a same-named town (the reason for the check): new evidence posted on #526.
- Meetings with no place at all, so no Follow (Atlanta, Tuscaloosa): #5470.
- A squeezed Government spending box in Home's right column on wide screens, already on `main`: #5482.
- Follow on cards from a followed topic and from the lenses: their endpoints don't serve the id. In the issue's contract
  as out of scope, and in `saved-decisions.md` under "Not built yet".

## Repo-Rule Compliance
- Issue first: #5479 with the four parts and `Story: CORE-4.2`; two dated notes record what was added to the contract.
  PR says `Closes #5479`; branch `feat/5479-home-card-follow`.
- No fabricated data, and a town is never matched by its name: see Scans.
- API reads the `public` schema only.
- UX, simple first: one more button in an existing row, and one short line that says what it does.
- Our users' data: the reader is told about the weekly email before the click.
- Neutral words: "Follow", "Following", "Turns on its weekly email".
- Docs with the change: `saved-decisions.md`, `top-navigation-decision.md`.

## Test Coverage
- Python, the five related files: 97 passed.
- Web, `src/components/feed`, `FollowTargetButton.test.tsx`, `SaveDecisionButton.test.tsx`,
  `WeeklyEmailSwitch.test.tsx`: 70 passed. Type check on the changed files: clean. eslint: clean.
- Browser, signed out, at 390 by 844 and 1440 by 900: the row above the picture, 44 pixel buttons, the email line, the
  sign-in prompt under the row with no button moving, no sideways scroll.
- Not checked: a real phone; a signed-in follow in a browser (covered by the button's own tests); the union legs
  against a database for every filter (read by the reviewer, and seven filter combinations run on the local warehouse).
