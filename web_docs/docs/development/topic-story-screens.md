---
title: Topic stories, screen by screen
description: Why the topic stories share the Data Center Story's screen machine, which screens a topic gets, and what was left out (#1224).
---

# Topic stories, screen by screen

[#1224](https://github.com/getcommunityone/open-navigator/issues/1224). Added 2026-11-26. Owner: "All the stories
should have horizontal scroll drill down with swipe like data center."

## Decision

Topic stories (`TopicStory.tsx`) use the Data Center Story's screen machine instead of a long page. The machine was moved
out of `DataStory.tsx` unchanged into `components/stance/useStoryScreens.ts` (landing on `?screen=`, writing the screen in
view back to the URL, the cover hold, keyboard paging, focus on the settled screen's heading), and one screen's markup into
`components/stance/StoryScreenFrame.tsx`, which `StoryScreenView` now renders. A copy would have drifted; both pages now
move, announce and focus alike, and `e2e/story-nav.check.mjs` checks both.

## Which screens

`utils/topicStoryScreens.ts` holds the list and `planTopicScreens`, which drops a screen whose data loaded empty, and a
screen whose only populated category is the clear outcome (all green: every meeting read had the public for it, every
bill enacted, every local vote advanced it, or what followed the meetings was only that clear outcome). Coming up,
Nonprofits and What happened follow the same rule ([#1509](https://github.com/getcommunityone/open-navigator/issues/1509)).
Overview and Recap always stay. **Changed 5 Dec 2026 ([#1692](https://github.com/getcommunityone/open-navigator/issues/1692)):** so does **What you can do** (`next-steps`), placed before Recap here and before Your answer in the Data Center Story. It is exempt from the drop rule (`FRAME` in `storyScreenOmit.ts`, `planTopicScreens`) and from the settle logic's drops, because it says what is missing instead of going empty: upcoming meetings when there are any, otherwise the count of governments we record in the place (and, with none, that many governments aren't in our recordings yet), the nonprofits on record, and Find your town. The logic is `utils/nextSteps.ts`, the screen `components/stance/NextStepsPanel.tsx`. A loading screen stays and says it is loading; a failed request stays. Nothing is
invented to fill a screen. The left-out rows are not written on the Overview. They are listed at
`/admin/story-quality` (`?story=`, `?state=`, `?city=`; admins only since #4146), which is the quality report for that story and place.
When nothing was left out, that page says so and does not draw a row per screen.

## When parts fail to load ([#1694](https://github.com/getcommunityone/open-navigator/issues/1694))

Since 16 December 2026, when two or more of a story's datasets fail to load, the story shows **one notice** at the top,
under the title bar: "N parts of this story could not be loaded right now", with one **Try again** that retries every
failed part at once. Each failed screen then keeps its quiet line ("This part of the data could not be loaded right
now") without a button of its own. A single failure keeps that screen's own Try again. A failed screen is still never
dropped as if it were empty, and nothing is drawn in place of its numbers. The rule is `utils/storyLoadFailures.ts`, the
notice `components/stance/StoryFailureNotice.tsx`, and `useStoryData` gives `retryFailed`. It covers the chart datasets
`useStoryData` loads on the Data Center Story; the separate panels (timeline, nonprofits, upcoming, outcomes) keep
their own lines.

Still open on #1694: fetching only the screen in view and the next one. That waits for the owner's call on what the
progress bar shows for screens not loaded yet.

## What was left out, and why

- **County drill-down and box transition** (#1195): the topic endpoints count meetings by state only. Adding a county
  grain needs a jurisdiction-to-county count for `topic_transcript_link`; until then the Overview says there is no county
  view.
- **Unit matrix "By who spoke"**: needs one record per meeting with its AI reading; `/api/topics/{id}/state-map` and
  `caption-facts` serve counts. The Who spoke screen draws the counts as bars in the topic's words.
- **A closing vote**: only the data center pack has a question; the Recap ends on Next story.
- **City grain**: #1186.

## Layout: one Next, one Close (owner, 2026-11-27)

The owner found the cover's two stacked buttons ("Start the … story →" and "Next story: … →") confusing and asked for one
green Next at the bottom right, always visible, and a Close (×) at the top right. So the topic stories draw their own bar
(the title sentence, the screen's word, Close and the segments) instead of `ScopeBar`, and one fixed `StoryNextButton`
replaces the inline Next, the floating Next, the phone bar's Next, the cover's pair and the next-story card. The last
screen's Next is a quiet Done that goes home: readers choose the next story there. The #1234 branch is building the same
pieces for the Data Center Story; when both are in, the two should share one Close and one Next component.

## One screen name (#1678)

On a wide screen the progress segment shows the screen's name, and that is the only label: the word at the
top right of the bar and the box above the headline do not repeat it. A phone has no segments, so the box
keeps the name. A column that still scrolls shows its scrollbar, and a "More below" line while it is not at
the end. The line sits in the column it describes, and turning it on is not measured as new content, so a
resize from a phone width to a desktop width does not keep rechecking it
([#4084](https://github.com/getcommunityone/open-navigator/issues/4084)). The fixed Next sits in padding under the screen, so it does not cover the figure. A wheel or
trackpad stops on the next screen (`useActs` holds the page to the neighbouring screen); it does not skip
one the reader has not reached.

## Swipe

`hooks/useSwipeNav.ts` turns a quick sideways flick (at least 50px, 1.5 times its vertical travel, under 800ms) into
Next/Back with passive listeners (the same file the #1234 branch adds), so the browser's own vertical scroll and snap keep working. It is used by the topic
stories; the Data Center Story can take the same hook.

## A link to a screen ([#1702](https://github.com/getcommunityone/open-navigator/issues/1702))

Landing on `?screen=` is an instant jump, and nothing is written to the address between one landing being torn down
and the next being set up (`useStoryScreens.ts`). The reasons and the check are in
[Data stories](../guides/data-stories.md), under "A link to a screen opens that screen".

