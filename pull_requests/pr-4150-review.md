---
pr: 4150
branch: fix/4145-places-dead-filters
title: "feat(places): minimum population and website filters work, with a real total"
issue: 4145
reviewed_at: 2026-12-16
head_sha: 37fbdfd19ba4bbceb1ed7b192007bcf92b1ada22
verdict: approve-with-nits
---

# Review of PR #4150

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## What I checked
- The list and the total are built from the same conditions (`_jurisdiction_branches`), so they can't disagree. The search conditions are the ones from before, moved into that function, plus the two new ones.
- User values reach the SQL as parameters, never as text in the query.
- If the count fails, the page leaves the total out. It doesn't show 0.
- A mixed search runs no extra query. Only a search for jurisdictions alone counts.
- Towns and special districts have no population on record, so a minimum leaves them out, and the page says so.

## Scans
- Secrets, fabricated data, personal data, destructive data changes: none found.

## 🔵 Nits
- The map isn't narrowed by the two new filters. The page says so when one is on.
- The total is kept in memory for an hour, like the other counts here.

## Found along the way
- `?county=` on Places shows as a filter but the API ignores it. It did before this PR too. Filed as #4151.

## Checks
- 9 new API tests, 64 existing search tests and 12 page tests passed. `tsc` is clean.
- On the local database, read-only: 85,656 places, 3,103 with 50,000 or more people, 38,421 with a website, 0 towns under a minimum of 10,000.
- In a browser: the filters, the URL, the request and the heading agreed through state changes, page 2, Back and Clear All.
