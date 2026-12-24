---
pr: 5256
branch: feat/5254-data-centers-topic-site
title: "feat(web): data centers topic site with its own front page and menu, behind a switch"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (the session that wrote the change; no second reader)
verdict: approve-with-nits
---

# PR Review: feat(web): data centers topic site with its own front page and menu, behind a switch

## Summary
A front page and menu for data centers, off by default, drawn from the story's own screens and requests.

## Scans
- Secrets: clean.
- Fabricated data: clean. An empty screen says so; no fallback numbers.
- Personal data: clean. No new data is served; names come through the parts that already shorten them.
- Nonprofit and neutral: clean. The neutral line is on every page (tested).
- Destructive data changes: none.

## Findings
### Blocking
None.
### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.

## Verdict
**approve-with-nits**, held for the owner.
