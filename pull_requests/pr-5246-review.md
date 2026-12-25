---
pr: 5246
branch: fix/5243-layout-step-1-bugs
title: "fix(web): repair the step 1 layout bugs across town, search, bills and news pages"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator, then a second reader for the neutrality line only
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
- Nonprofit and neutral: one blocker found by the second reader and fixed (see Findings).
- Destructive data changes: none.

## Findings
### Blocking
None open.

Found by the second reader and fixed: the Policy map (`web_app/src/pages/PolicyMap.tsx`), a page about legislation, did
not show the neutrality line. It now renders `NeutralLineNote` under the page heading, and the page is in the list in
`web_app/src/utils/neutralLine.test.ts`. That test file passes (14 of 14). The page was not checked in a browser. The
second reader did not re-review the rest of the change. `origin/main` was merged in without conflicts.
### Should fix
None open.
### Nits
- A headline that names only a city in another state still counts as local. This is written in the doc.
- The Policy map buttons are cut off at 390 wide, before and after this change.
- `dbt parse` was not run: no warehouse in the session that wrote this.

## Verdict
**approve-with-nits**, held for the owner.
