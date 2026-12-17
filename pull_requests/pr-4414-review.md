---
pr: 4414
branch: docs/4406-site-map-marks
title: "docs(site-map): mark the town page, How it works guides and search date range as built (#4406)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 1721f20abf88128070ba367023b00829835654ca
verdict: approve-with-nits
---

# PR Review: docs(site-map): mark the town page, How it works guides and search date range as built (#4406)

## Summary
Docs only: brings the marks and totals on the site map page up to date with the code.

## Scans
- Secrets: none.
- Fabricated data: none. No figures besides the mark counts, which match the changes.
- Personal data: none.
- Destructive data changes: none.

## Findings
- 🟢 Nit: the totals are kept by adding up each change rather than by one count of every line, since table cells and list lines carry marks too.

## Test Coverage
- Docs only; the Documentation Build check builds the page.

## Scope of Change

- 2 files changed, 78 insertions(+), 26 deletions(-)
- Areas touched: web_docs
- Range reviewed: `origin/main...1721f20ab`

## CI Status

The required checks must be green on the final commit before merge.

## Verdict

approve-with-nits. Merge when the required checks are green.
