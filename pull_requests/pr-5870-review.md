---
pr: 5870
issue: 5864
branch: feat/5864-around-you
title: "feat(web_app): what is around you, in My block"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: de865fec4738e0618ec660f619f010922e90621c
verdict: approve-with-nits
---

# PR 5870: what is around you, in My block

## Summary
A reader sees what our maps hold in their neighborhood, wider neighborhood, ZIP code and town, one kind at a time, with a count, a map and a list. It is on Home under My block, on `/near-home`, and one link away in Reels.

## Scope of Change
- `AroundYou.tsx`, `AroundMap.tsx`, `aroundYou.ts`, `aroundPopup.ts`: the panel, its map and its words, with tests.
- `BlockFeed.tsx`, `NearHomePage.tsx`, `ReelsPage.tsx`: where it shows.
- `api/routes/my_block.py`: the oldest crash day, and parking spaces by permit and for customers.
- Docs: `my-block-around-you.md`.

## Findings
### 🔴 Blocking
None left. An earlier review found that, with a time picked, the page said a town had no deadly crashes when it had some in other years. The buttons and the "none on record" line now stay on every year we hold, only the title, map and list follow the time picked, and a test checks it.

### 🟡 Should fix
- A town's deadly crashes are counted two ways: 60 here and 48 on the traffic safety pages. The info text says so; #5869 makes them the same.

### 🔵 Nits
- The list has at most 500 of a kind, and says so.
- A crash's road name is as the federal record writes it ("US-E Skyland Blvd SR-7").
- The food lists can hold one food bank more than once, as the services page does.

## Rules checked
- **Privacy:** the reader's area goes in the request's body and the browser's history step alone; a test checks that the page never prints it. Shelters with a private location are never counted. No resident is named.
- **No made-up figures:** a kind that couldn't be read is never shown as none, and parking spaces are never estimated.
- **Chart rule:** the map is in `ChartFrame` with a title and a legend, and every source listed is credited.
- **UX:** one kind on the map at a time; buttons at least 44 px; no sideways scroll at 390 px.
- **Neutral:** counts only. Nonprofits of every faith and none are listed alike.
