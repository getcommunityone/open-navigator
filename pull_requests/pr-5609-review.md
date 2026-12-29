---
pr: 5609
branch: feat/5588-official-links
title: "feat(data): official links for local code, permits, licenses, trash, short-term rentals and property tax"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 305d8dd98386151f7eb6fc054f707793dec60391
verdict: approve-with-nits
---

# PR Review: Official links

## Summary

`public_service_link` grows from 2,481 rows (311 and boat registration) to about 8,250. The new rows are the code of ordinances for
3,699 cities, 677 towns and 332 counties, from links our survey of government websites already held; five places' own pages read by hand;
and Alabama's list of county property tax offices. No page looks different yet: My Block (#5587) will read it.

## Scope of Change

One staging model, one view, the rules in one macro file, the served table, the hand-read seed, the survey's link rules, the API and MCP
service names, tests and docs.

## CI Status

All required checks passed on the commit before this file. They run again on the commit that adds it.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None left. The independent reviewer found and fixed six, each with a test:

- Three links carried a code for one person's mailing or visit, and one source page had a name before its address. Those parts are cut.
- Nine places pointed at the wrong book (zoning, meeting papers, a charter alone, one law). Three are fixed and six left out.
- About 60 code links opened at one chapter instead of the front of the code.
- The survey would have waited out a "One moment, please" bot check in a browser. It now stops there.
- Links on pages that set their own base address were built wrong.
- 44 places had been left out by mistake.

### 🔵 Nit (Minor)

- Two served links are known to be off: one city's code page now answers 404, and one county's "County Code" opens its land use code.
- 31 places have only an unclear link to one chapter, so they get no row.
- Not every checked link could be opened: 13 of the first 100 and 19 of the second 89 refused an automated read or did not answer.

## Neutrality, privacy and content safety

Links to governments' own pages and code publishers only, with the page and the date they were read. The law is linked, never copied.
No person's name or address is in the table. A site that refused us gives no row.

## Verification

- The finished query, run read-only on the real data: 8,251 rows, 8,251 different ids, none missing a source or a date.
- 86 of 87 links right on a random draw, 67 of 70 on a second draw aimed at the riskier ones.
- 139 related tests passed after the last merge of `main`; 582 more passed during review.
- Not run yet: the table's own dbt tests. They run when I rebuild it on the local database after the merge.
