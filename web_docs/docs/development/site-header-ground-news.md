---
title: Site header (Ground News–style layout)
description: Two-row shared header — primary nav with search, then a trending topics strip from real hot-topic data.
---

# Site header (Ground News–style layout)

Issue [#1513](https://github.com/getcommunityone/open-navigator/issues/1513). Decided 2026-11-28.

## Layout

`web_app/src/components/SiteHeader.tsx` is the only shared top nav (home and every Layout route).

1. **Top row:** mobile menu · brand · Data Stories / How It Works · place scope · search and advanced-filter icons · compact Register/Login dropdown or signed-in profile at the far right.
2. **Trending row:** rising-arrow mark and horizontally scrolling pills from `useHotTopics` + `LIVE_STORIES` (the same source as the home topic strip). On home, choosing a pill switches the map below using `?topic=` and keeps the active place. The selected pill is highlighted. The row stays on one line and arrows scroll to more topics. On other pages, live stories link to `/stories/:id` and other topics open `/search?q=…` with the place carried.

The hamburger is available on mobile. The brand links home and the magnifying glass is the header’s search control. The account dropdown shows the sign-in providers for guests and profile actions for signed-in users, with their avatar or initials on the right. The magnifying glass opens a popup with focus in the search box and the current trending topics as pills. Submitting the form or choosing a pill opens `/search` with the query and the current place parameters. Escape or the close button dismisses the popup. The sliders open the right-hand Advanced Filters drawer on Search, carrying the active place. On Search they preserve the current query and filters. The place selector still opens the location picker. A thin divider separates the header from the page. The header uses the existing white and teal palette. Active primary links have a thick teal underline, and the place selector, account controls, and trending pills use teal accents.

## Not copied from Ground News

Topic pills are never hard-coded names — only API / live-story data (No Fabricated Data).
