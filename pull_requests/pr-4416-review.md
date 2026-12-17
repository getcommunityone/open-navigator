---
pr: 4416
branch: feat/4412-archive-by-month
title: "feat(newsletter): the Our Town Weekly archive groups past editions by month (#4412)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 3e481655b0e511921ecfa8e3b27153e85f88275a
verdict: approve-with-nits
---

# PR Review: feat(newsletter): the Our Town Weekly archive groups past editions by month (#4412)

## Summary
Front end and docs: the newsletter archive groups weeks by month inside each year.

## Scans
- Secrets: none.
- Fabricated data: none. Months come from each edition's own `week_start`.
- Personal data: none.
- Destructive data changes: none.

## Findings
- 🟢 Nit: a week that starts on, say, March 30 sits under March even though most of its days are in April; the month is the one the week starts in, as the issue's contract says.

## Test Coverage
- `groupArchive` across two years and two months; the rendered archive shows the month headings in order with each week's link under its month.

## Scope of Change

- 5 files changed, 107 insertions(+), 28 deletions(-)
- Areas touched: web_app, web_docs
- Range reviewed: `origin/main...3e481655b`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
