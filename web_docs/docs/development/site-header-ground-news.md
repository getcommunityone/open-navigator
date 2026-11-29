---
title: Site header (Ground News–style layout)
description: Two-row shared header — primary nav with search, then a trending topics strip from real hot-topic data.
---

# Site header (Ground News–style layout)

Issue [#1513](https://github.com/getcommunityone/open-navigator/issues/1513). Decided 2026-11-28.

## Layout

`web_app/src/components/SiteHeader.tsx` is the only shared top nav (home and every Layout route).

1. **Top row:** mobile menu · brand · Home / Data Stories / Search / How It Works · place scope · search and place-filter icons · Login (outline) + Register (solid), or the signed-in account control.
2. **Trending row:** rising-arrow mark and horizontally scrolling pills from `useHotTopics` + `LIVE_STORIES` (the same source as the home topic strip). Live stories link to `/stories/:id`; other hot topics open `/search?q=…`. Place params ride along.

The hamburger is available on mobile. The magnifying glass opens a popup with focus in the search box and the current trending topics as pills. Submitting the form or choosing a pill opens `/search` with the query and the current place parameters. Escape or the close button dismisses the popup. The sliders open the place picker. The header uses the existing white and teal palette. Active primary links have a thick teal underline, and the place selector, account controls, and trending pills use teal accents.

## Not copied from Ground News

Subscribe is not a product we have; Register stands in for the solid CTA. Topic pills are never hard-coded names — only API / live-story data (No Fabricated Data).
