---
sidebar_position: 58
title: Home topic request budget
description: The home page fetches only the shown topic's heavy paths; other topics wait (#3479).
---

# Home topic request budget

## Problem

On 2026-12-13 a cold home page load under load average 16 fired dozens of topic paths at once
(states, outcomes, timeline, caption-facts, upcoming, yoy). Several ran 50–210 s; the browser aborts
at 20 s (`REQUEST_TIMEOUT_MS`), and API workers died mid-request (`Child process … died`).

## What we do

- **Only the shown topic fetches.** While `?topic=` names a story other than data centers, the home
  hero does not call data-centers caption facts, map quotes, state counts, timeline, heat, or
  question reads (`homeDataCenterQueriesActive`, `HomeDataStories`). The card for the asked topic
  fetches its own paths. Prefetch on pill click still warms the next topic before the swap.
- **Data centers by default.** With no `?topic=` (or `topic=data-centers`), the data-centers paths
  run as before.
- **Still open on #3479:** run home-route sync work in a threadpool so a busy event loop cannot kill
  a worker, and measure a cold home page under load after that. This page covers the request-budget
  slice only.

## Read first

- `web_app/src/utils/homeTopic.ts` (`homeDataCenterQueriesActive`)
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/hooks/useStoryScope.ts` (`enabled`)
- Issue [#3479](https://github.com/getcommunityone/open-navigator/issues/3479)
