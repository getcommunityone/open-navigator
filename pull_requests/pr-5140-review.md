---
pr: 5140
branch: feat/2554-al-county-officials
title: "feat(dbt): serve Alabama's county officials from the Secretary of State's lookup"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 1cfe048a6
verdict: approve
---

# PR Review: feat(dbt): serve Alabama's county officials from the Secretary of State's lookup

## Summary

270 Alabama county officeholders join `contact_official`. The first local build took 24 minutes because of an older
website lookup, so that lookup is rewritten here too. This review was written by the session that wrote the change.

## Scope of Change

- `stg_al_sos__office` (new), `contact_official` (new leg, website lookup), two new tests, contract, docs, citation

## Evidence (local warehouse, 2026-12-23)

- **Officials:** 270 rows in all 67 counties, each with a phone and the county's website. None was listed before.
- **Same table:** old and new lookups give the same 92,053 ids and the same number of websites (42,531).
- **Changed websites:** 939 officials. The ones looked at are town officials who showed the school district's site,
  because the two share a name and the old tie was broken at random. The new test finds no such row now.
- **Build:** 1,436 seconds before, 5 seconds after. All tests pass.

## Findings

### 🔴 Blocking (Critical)

None. Officeholders in their public role only; courthouse addresses stay in bronze and no email is added.

### 🟡 Should fix (Important)

None here. `person_government` has the same lookup and the same fault; it gets its own issue.

### 🔵 Nit (Minor)

None.

## Verdict

**approve**
