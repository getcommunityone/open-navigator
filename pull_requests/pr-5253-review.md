---
pr: 5253
branch: feat/5252-search-help-events
title: "feat(search): start on the page's topic and place, and find public help and events"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (the session that wrote the change; no second reader)
verdict: approve-with-nits
---

# PR Review: feat(search): start on the page's topic and place, and find public help and events

## Summary
Search starts on the page's topic and place, and gains two result types: public help and events. Both read served tables
the site already uses.

## Scans
- Secrets: clean.
- Fabricated data: clean. A failed count is left out, never shown as 0 (tested).
- Personal data: clean. A withheld or unknown shelter address is dropped in the SQL, in the result and on the card (tested at each layer).
- Content safety: a word filter with tests covers both new types and the events list.
- Nonprofit and neutral: clean.
- Destructive data changes: none.

## Findings
### Blocking
None.
### Should fix
None open.
### Nits
- Speed on the real tables is not measured. Both are read whole for each word search.
- The line above the results reads "Showing 1–2 of 2 public help".
- The new tabs make the phone's list of tabs one row longer.

## Verdict
**approve-with-nits**, held for the owner.
