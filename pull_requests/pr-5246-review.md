---
pr: 5246
branch: fix/5243-layout-step-1-bugs
title: "fix(web): repair the step 1 layout bugs across town, search, bills and news pages"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (the session that wrote the change; no second reader)
verdict: approve-with-nits
---

# PR Review: step 1 layout bugs

## Summary
Fixes the 13 bugs the owner listed as step 1 of the new layout. The page fixes are small edits to existing files. The two
larger ones are the Policy map, which now counts served bills with the bill list's own rules, and news filing, which drops
a story whose headline names another state. Each data fix has a test on sample rows; none has been seen on the live site's
data. On hold: the owner asked that nothing in this series be merged yet.

## Scope of Change
-  41 files changed, 675 insertions(+), 285 deletions(-) (pictures and generated types included)
- Areas touched: api / web_app / web_docs / dbt_project
- Range reviewed: `origin/main..d07a063d9`

## CI Status
Read the checks on the pull request; they had not finished when this was written.

## Scans
- Secrets: clean.
- Fabricated data: clean. Sample rows are only in tests and in pictures labelled as sample data.
- Personal data: clean. Leaders' names link to pages that already exist.
- Nonprofit and neutral: clean.
- Destructive data changes: none.

## Findings
### Blocking
None.
### Should fix
None open.
### Nits
- A headline that names only a city in another state still counts as local. This is written in the doc.
- The Policy map buttons are cut off at 390 wide, before and after this change.
- `dbt parse` was not run: no warehouse in the session that wrote this.

## Verdict
**approve-with-nits**, held for the owner.
