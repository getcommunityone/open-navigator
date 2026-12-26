---
pr: 5373
title: "fix(web_app): deduplicate stories and vary card pictures on town pages (#5346)"
branch: fix/5346-dedup-stories-and-pictures
base: main
verdict: approve-with-nits
reviewer: Claude Sonnet 5.5
reviewed_range: origin/main...HEAD (3efcecae3)
blocking: 0
should_fix: 3
nits: 4
---

# PR #5373 review: deduplicate stories and vary card pictures (#5346)

## Summary

The PR changes seven files in `web_app/`. It does three things:

- It adds `pickDistinctPicture` and `distinctStoryPictures`, which swap a repeated picture for a neighbouring one.
- It drops repeated titles in `topStories`.
- It stops the lead news story from showing again in `LatestNews` and `TownTopicsOverview`.

The scans found nothing blocking. The changes touch only the web app, so database, privacy and neutrality rules don't apply.

## Scans

| Scan | Result |
|---|---|
| Secrets | None. |
| Fabricated data | None. Pictures are decorative and picked from the record's own title or topic. No numbers were added. |
| Personal data | None. |
| Privacy and data ethics | Not affected. |
| Nonprofit and neutral | No new wording about legislation, candidates or religion. Picture swaps don't change any claim. |
| Destructive or bulky data | None. |

## Checks

- **Not run:** `npx tsc --noEmit` needed approval and didn't run, so there is no local type-check result.
- **Not run:** I didn't read CI on `HEAD_SHA`. The GitHub MCP server failed to connect here. The author should confirm Frontend Build, PR conventions and the other required checks are green before merging.
- **Not run:** I didn't open the issue body or the PR description. `Closes #5346` and the four issue parts are unchecked.
- **Not run:** I didn't run the new test file. The AGENTS.md rule is to run only changed tests, and I did a read-only review.
- The branch name `fix/5346-dedup-stories-and-pictures` follows the convention. The latest commit message is Conventional Commits.

## What I checked

### `pickDistinctPicture` and `distinctStoryPictures`

- **Neighbour names exist.** Every name in `PICTURE_NEIGHBORS` is in `STORY_PICTURES`, apart from `'community-center'`.
  - `'community-center'` is not in `STORY_PICTURES`. The `.filter(...)` on the `public-meeting` entry removes it at runtime, so it is harmless.
  - The cast `'community-center' as StoryPictureName` defeats the type check that would otherwise catch a typo. This is a nit (N1).
  - The other entries are typed `StoryPictureName`, so `tsc` catches a bad name there.
- **Fallback chain is sound.** It tries `primary`, then the neighbours, then the first unused picture in `STORY_PICTURES` order, then `primary` itself.
  - There are 35 pictures, so a single row never runs out in practice.
  - The last fallback walks `STORY_PICTURES` alphabetically. A row of five or more duplicates of a topic with no neighbour list (for example `animals`) falls back to `airports`, then `animals`, and so on. That is deterministic but can be unrelated to the story, such as an airport on an animal story. Only 10 pictures have neighbour lists, so most topics reach this fallback at the second duplicate.
  - The risk is mismatched pictures and unrelated stories sharing a picture. This is N2.
- **Behaviour on `distinctStoryPictures`.** It keeps the first card's primary picture and gives later duplicates a neighbour. This is correct and is what the test checks.

### `topStories` title dedup

- **Dropped meetings.** The title key is the lower-cased title with whitespace collapsed. Meeting titles are often generic ("Regular Meeting", "City Council"), so two real meetings from different bodies in one week collapse into one. A decision with the same title in an earlier position also hides a meeting. The rule drops by title alone and ignores the source video or date. See S3.
- **Hidden titles.** `keepUnique` runs over all decisions before `.slice(0, max)`. The 4th and later decisions mark their titles as seen even though they aren't shown, so a meeting with a matching title is dropped for no visible reason. Slicing before the title set is built, or building the set from only the shown cards, would avoid this. See S3.
- The duplicate test passes in principle. It checks only the case of two duplicate decisions.

### `excludeNewsStories` when `TopStories` isn't shown

This part is correct.

- `TownFrontPage` computes `showTopStories` with the same condition that renders `<TopStories>`: `edition && (stories.length > 0 || weeks.length > 1)`. It sets `leadNews` to null otherwise, so `LatestNews` keeps every story when there is no hero.
- `HomeYourTown` repeats the same condition inline and only excludes the lead story when `TopStories` renders.
- `TopStories` inserts `leadNews` at index 1, or index 0 when there are no stories, and shows the first three cards. So the lead card is always inside the visible slice and is never hidden after being removed from the list below.
- `excludeNewsStories` returns the same object when nothing changes, which avoids a re-render.
- Nit: `HomeYourTown` has the condition inline, which duplicates the logic. See N3.

### `StoryCard` `avoidPictures` with async `useMeetingHeadline`

This is the weakest part of the fix. See S1.

### `TownTopicsOverview` exclusion

See S2.

## 🟡 Should fix

### S1. Dedup in `TopStories` tracks a different picture than `StoryCard` shows

- **Where:** `web_app/src/pages/town/TownFrontPage.tsx`, the `usedPics` loop. `web_app/src/components/place/StoryCard.tsx`, the `picture` computation.
- **What:**
  - `TopStories` picks each card's picture from the line's own title (`storyPicture(c.line)`) and records it in `usedPics`. It passes `avoidPictures` to `StoryCard` as a copy of the set from the cards before it.
  - `StoryCard` recomputes its base picture from `d?.headline` when `useMeetingHeadline` loads. Before the headline arrives, it uses the line's title.
  - The picture rendered after the headline loads can therefore differ from the one recorded in `usedPics`.
  - Cards later in the row avoid the recorded picture, not the one on screen. Two cards can end up with the same picture, or an avoided picture is one the earlier card never displays.
  - The picture can also change when the headline loads, so the card changes image after first paint.
- **Fix:** keep one source of truth for the picture and avoid the mismatch.
  - Lift the headline lookup into `TopStories`, or
  - have each `StoryCard` report the picture it settled on to its parent, or
  - compute the base picture the same way in both places.
- **Guard:** no test covers it (see S3 and the tests section).

### S2. `TownTopicsOverview` filters on the wrong id

- **Where:** `web_app/src/pages/town/TownFrontPage.tsx`, `shownNewsIds` and `TownTopicsOverview`.
- **What:**
  - `shownNewsIds` is built from `news_story_id` values on the news feed. `TownTopicsOverview` filters its public-safety items with `item.news_item_id`.
  - `NewsItem` types `news_story_id` and `news_item_id` as separate fields, and `news_item_id` can be null. The two ids are not documented as the same space, so the id filter probably never matches. Only the title filter runs.
  - The title filter is an exact match after trimming and lower-casing. A headline that differs by punctuation or a publisher suffix still repeats.
  - `shownNewsIds` and `shownNewsTitles` cover all items in the news feed, not just the one or few `LatestNews` and the hero show. Items that are never displayed still hide matching topic-overview items.
- **Fix:** compare ids in the same space, using `news_item_id` on both sides, and build the exclusion sets from what is displayed.

### S3. Tests don't guard the headline fix

The new test file covers pure helpers, `ComingUp` and `PublicSafetyNewsSection`. It does not cover the user-visible problem from #5346: repeated pictures and repeated stories in the main hero and sections.

- **`TopStories` pictures.** No test renders `TopStories` with three cards sharing a picture and checks the images are distinct.
- **`StoryCard` and `avoidPictures`.** No test exercises it, including the async headline case from S1.
- **`pickDistinctPicture` edge cases.** No test covers a primary with no neighbour entry, all neighbours used, or the final fallback. No test checks that every `PICTURE_NEIGHBORS` name is in `STORY_PICTURES`.
- **`excludeNewsStories`.** Only the pure function is tested. No test checks that `TownFrontPage` or `HomeYourTown` drops the lead from `LatestNews`, or keeps it when `TopStories` isn't shown.
- **`TownTopicsOverview` exclusion.** Nothing tests it, so S2 would not be caught.
- **`topStories` meetings.** The test covers duplicate decisions only. Nothing covers the hidden-title case or duplicate meetings.
- **Test style.** The `distinctStoryPictures` and `excludeNewsStories` tests reach through `as Record<string, unknown>` and `typeof fn === 'function'`. These read like leftovers from writing the test before the code. Import the functions directly.

## 🔵 Nits

- **N1.** Remove the `'community-center' as StoryPictureName` cast and filter from the `public-meeting` neighbour list. It is dead code that bypasses the type check.
- **N2.** Give every picture a neighbour list, or fall back to a picture for the same topic family. The final alphabetical fallback is unrelated to the story. Only 10 of 35 pictures have neighbours.
- **N3.** The condition `edition && (stories.length > 0 || weeks.length > 1)` now appears in three places (`TopStories` render in both files, plus the new `showTopStories`). Share one helper so the three can't drift.
- **N4.** `PublicSafetyNewsSection` computes the distinct pictures from every item, but the render shows only the lead and the rest. This is correct, but a one-line comment would help. In `TopStories` the `avoid` copy is made even for `NewsStoryCard`, which doesn't use it.

## Compliance

| Rule | Status |
|---|---|
| Issue first and branch name | Branch follows `<type>/<issue>-<slug>`. Issue and PR body not checked (GitHub MCP unavailable). |
| Conventional Commits | Yes for the latest commit. |
| No fabricated data | Pass. |
| New Python in `packages/` | N/A. |
| Docs | The change is small and visual. If the story-picture rules are documented in `web_docs/docs/development/story-pictures.md`, a line about distinct pictures per row belongs there. The PR doesn't touch it. |
| Scope label and match evidence | N/A. |

## Verdict

**approve-with-nits.** Nothing blocks. The title dedup and news exclusion are correct in the cases they target, and the picture swap works for the pure helpers and for `ComingUp` and the public-safety section. S1 means the hero row can still show a repeated or changing picture once headlines load, and S3 means no test would catch it. I recommend fixing S1 to S3 in this PR or in a follow-up that is logged as its own `action-item` issue. Before merging, confirm CI is green on the latest commit, since this review didn't check it.
