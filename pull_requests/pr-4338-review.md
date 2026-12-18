---
pr: 4338
branch: fix/4337-publish-list-new-tables
title: "fix(hosting): put 40 new tables on a publish list and give new tables their keys and indexes"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: publish lists and keys for new tables

## Summary

The Lakebase publish now knows the 40 served tables added since 2026-12-07, and gives a newly published table the
warehouse's primary key and indexes. Merging publishes nothing.

## What was checked

- **Lists.** Each table's readers in `api/` and its dbt sources were looked up before it was placed. Tables built from
  the Claude meeting reads stay held back (#3076). Requests that people send are never copied, and are excluded from the
  public backup.
- **Privacy.** The columns of nine tables holding contacts, comments, votes, photos, grants and weekly items were
  listed. The contact tables hold offices' phone and email with their source; the two comment tables hold counts or
  sides, with no speaker names.
- **Neutrality.** `alpr_local_group` lists groups on one side of a debate and is held back until it is checked (#4310).
- **Keys.** Each index is built after the swap, in its own transaction, so a failure leaves the published table in place.
  Neon targets skip the step, so their size budget is unchanged.
- **Rehearsal.** 155 tables were published to a throwaway local database: 152 copied, 3 refused by the shrink guard,
  none failed. The home page's meetings request went from 500 to 200.

## Findings

### Blocking

None.

### Nits

- The 2026-12-07 production copy has no `pg_trgm` extension, so name search indexes were skipped with a warning in the
  rehearsal. Expect the same in production.
- Adding a primary key briefly locks a table that has just been published for the first time.
- The eight largest tables were not part of the rehearsal.
