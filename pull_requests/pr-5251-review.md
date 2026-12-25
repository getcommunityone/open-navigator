---
pr: 5251
branch: feat/5250-national-page-tiles
title: "feat(web): National page opens with the map, then one simple tile per topic"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (the session that wrote the change; no second reader)
head_sha: 70b494794b984c104ec47410901272dcf228742e
verdict: approve-with-nits
---

# PR Review: feat(web): National page opens with the map, then one simple tile per topic

## Summary
The National page follows the owner's design: the map tile, eight picture tiles, Coming soon and More ways to look. A tile
shows a count only where a source we hold gives one. One small read-only endpoint counts shelters. The owner released the
earlier hold on December 24, 2026.

## Scans
- Secrets: clean.
- Fabricated data: clean. A topic with no source, or a failed count, shows its description; no made-up zero (tested).
- Personal data: clean. The shelter count excludes private shelters with the same filter as the map (tested).
- Nonprofit and neutral: clean. The nonprofit line is on the page.
- Destructive data changes: none.

## Checks
4070 front-end tests passed, type check and build passed, on a tree with this branch and #5274. On the built page each of
the six ⓘ buttons opened without leaving the page, and a tile click opened its topic. No page errors.

## Findings
### Blocking
None.
### Should fix
None open.
### Nits
- The map tile's "19 census measures" and the meeting counts have no ⓘ of their own.
- "What the data center records cover" is no longer on this page, as the design has no such section.
- The job center count downloads about 2,000 points to count them.

## Verdict
**approve-with-nits**
