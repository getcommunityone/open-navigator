---
pr: 5261
branch: feat/5259-short-term-rentals-topic-site
title: "feat(web_app): short-term rentals get their own topic site, off by default"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: second reader (a separate session from the author), after the coordinator's first pass
verdict: approve-with-nits
---

# PR Review: feat(web_app): short-term rentals get their own topic site, off by default

## Summary
A front page and menu for short-term rentals, off by default, drawn from the story's own screens and requests.

## Scans
- Secrets: clean.
- Fabricated data: clean. An empty screen says so; no fallback numbers.
- Personal data: clean. No new data is served; names come through the parts that already shorten them.
- Nonprofit and neutral: clean. The neutral line is on every page (tested).
- Destructive data changes: none.

## Findings
### Blocking
Found by the second reader and fixed on this branch:
- When `/api/short-term-rentals/rule-areas` returned `available: false` (the rules are not held), the rules page said
  "We haven't read a town's short-term rental law" for the state, a claim the record does not support. It now says
  "No data available." (tested).

### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.

## Verdict
**approve-with-nits**. Run here: `TopicSiteRules.test.tsx`; CI runs the rest.

The author's first review marked this PR "held for the owner". The second reader did not lift that hold: whoever merges
checks that the owner has asked for it.
