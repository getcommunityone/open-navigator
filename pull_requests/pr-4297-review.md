---
pr: 4297
branch: feat/4268-search-by-date
title: "feat(search): limit results to a date range"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: search by date

## Summary

`/api/search/` takes `date_from` and `date_to`, and the six kinds of result that have a date obey them in both the rows and
the counts. The page offers Any time, Past 30 days, This year or the reader's own dates, keeps the days in the address and
shows them as a chip.

## What was checked

- **Rows and counts use the same clause.** Each search function and its `count_*` partner call `date_range_where` or
  `decision_date_exists`, and every count's cache key includes the dates.
- **Values are bound, never pasted into SQL.** The column names are constants in the code.
- **Column types, read from the local warehouse:** `bills.latest_action_date`, `event_documents.event_date`,
  `event_meeting_document.doc_date` and `data_center_meeting_mention.meeting_date` are real dates. `event_meeting` keeps
  text, so only a value shaped like a date counts.
- **Scope label rule.** The chip gives the days themselves, and a line says which kinds are left out.
- **Only an undated kind ticked** (officials, since June 1): the page says why nothing shows and offers to remove the dates.
  The API answers zero rows, not every row.
- **Local laws** has its own list with no date filter, so its tab steps aside while dates are set.
- **Speed.** With words to match, the date index is avoided on purpose (58 s against 0.5 s for "zoning" in Texas); the
  reason is in the code and the guide.
- **Tests:** 3,501 web tests, the type check and 157 search Python tests pass after merging main.
- **Browser:** 320, 390 and 1,280 px. The total equals the sum of the kinds shown (1,254), and nothing scrolls sideways.

## Findings

### Blocking

None.

### Nits

- The list of dated kinds is written twice, in `api/routes/search.py` and `web_app/src/utils/searchDates.ts`. Each names the
  other, but no test compares them.
- A browser tab left open past midnight shows "Past 30 days" as chosen dates the next day. The days searched stay right.
