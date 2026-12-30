---
pr: 5649
branch: feat/5597-maps-reader-state
title: "feat(maps): Maps opens on the reader's state and lists the meetings behind its colors"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 59c261c56c925e99dfd6c99bd276d21f81ce0378
verdict: approve-with-nits
---

# PR 5649 review

## Summary
Maps opens on the reader's own state. The Local issues map lists the decisions and the meetings behind its colors, and a county can
be opened from the map or a menu.

![Alabama's data center map on a computer and a phone, and with Jefferson County open](https://github.com/getcommunityone/open-navigator/blob/59c261c56c925e99dfd6c99bd276d21f81ce0378/pull_requests/assets/5649/maps-alabama.png?raw=true)

## Scope of Change
- API: `counted-meetings` reads only columns the served view has, takes `jurisdiction_ids`, and gives each row its matched words and their
  start. Types regenerated. No table or model changes.
- Web: `MeetingTopicView`, `MeetingsBehindMap` (new), the County menu, the ranked list, `mapsEntryHref`, and the header's and Home's Maps links.
- Docs: the site guide, data stories, trend measures and the navigation decision.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### 🔵 Nits
- With no county open, the title names the place that is highest, not the state (#5631's wording). The menu, the caption and the list
  heading name the state.
- Maps still opens on Community data (household income). Opening on Local issues belongs to #5633.
- On a phone the page is long: the list, then the figures, the ranking and the trend.

## Neutrality and privacy
- Ranks and comparisons use the share of recorded meetings, only where there are at least 20 recorded meetings and 3 on the topic. The
  rest are left out and counted.
- A passing mention is never shown as a decision: "The words came up at least once. That doesn't mean anything was decided."
- Titles and excerpts go through the same name, address and safety steps as the stories. A title about a student's event is left out.
- The neutral line stays beside the map.

## Verification
- `pytest`: 47 passed. `vitest` on the changed files: all passed after the merge (180, then 89 on the five files that changed again). `npx tsc --noEmit`: exit 0.
- As a Tuscaloosa reader at 390 and 1440 wide: Maps opened with `?state=AL`, Local issues kept Alabama, Jefferson County showed 26 in
  the title's list and in the panel, and switching back kept the state and the county. No page errors, no sideways scroll.
