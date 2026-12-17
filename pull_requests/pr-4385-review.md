---
pr: 4385
branch: feat/4219-local-news-tab
title: "feat(places): a Local News tab on a town's pages, from the stories we hold (#4219)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 22bca69c0bbdcbd4c5ff77fa892d2d8923c0bcd9
verdict: approve-with-nits
---

# PR Review: feat(places): a Local News tab on a town's pages, from the stories we hold (#4219)

## Summary
Adds an exact place filter to `GET /api/news`, a Local News tab at `/jurisdiction/:id/news` and a three-headline block on a town's front page. The tab appears only when the town has a story.

## Scans
- Secrets: none in the diff.
- Fabricated data: none. Every headline comes from `news_story` through the same gates (private names, school topics, bad links, duplicates). The test fixtures stay in tests.
- Personal data: no new fields served. Headlines still pass the private-name gate in `apply_gates`.
- Destructive data changes: none. No dbt, SQL writes or deletions.

## Findings
- 🟢 Nit: the layout requests a town's news on every town page to decide whether to draw the tab. The result is cached for 30 minutes and shared with the front page and the tab, the same pattern as Events.
- 🟢 Nit: `api/routes/news.py` and its test aren't in ruff's format on main either, so they weren't reformatted here to keep the diff small.

## Test Coverage
- API: the exact place filter adds `$5` only when an id is given; a bad id returns 422.
- Front end: the tab order with and without stories; the front page block shows three of four, names the newsroom, links to the tab, shows a search-only story as plain text with "Search for this story", and draws nothing with no stories.
- Checked in a browser at Leavenworth County (with stories) and Tuscaloosa (none).

## Scope of Change

- 15 files changed, 268 insertions(+), 25 deletions(-)
- Areas touched: api, tests, web_app, web_docs
- Range reviewed: `origin/main...22bca69c0`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
