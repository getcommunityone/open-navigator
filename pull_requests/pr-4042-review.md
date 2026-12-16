---
pr: 4042
branch: feat/3102-str-where-allowed
title: "feat(short-term-rentals): map tab showing where Tuscaloosa allows short-term rentals"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: general-purpose subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: map tab showing where Tuscaloosa allows short-term rentals

## Summary
Adds a "Where it's allowed" layer to the short-term rentals map: the areas of Tuscaloosa where its zoning ordinance sets
different rules, with the rule and section for each. The reviewer compared every reader-facing sentence with the
ordinance text and read the SQL, loader, API and layer logic. It found four things to fix and four nits; all four fixes
and three of the nits are in the branch. It works on the home map and the story page, on desktop and phone.

## Scope of Change
- Files changed: 30 (1436 insertions(+), 28 deletions(-), excluding generated types)
- Areas touched: dbt_project / packages / api / web_app / web_docs
- Range reviewed: `fa8f6d876..0c10ac5be`

## CI Status
Read from GitHub on the latest commit before merging; merging requires all four required checks green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. Every rule cites its section; a place with no rows shows no tab.
- **Personal data:** clean. Laws and public boundaries only. Bronze keeps the layers' staff editor names, not served.
- **Destructive or bulky changes:** clean. The loader only inserts and updates; new tables only.

## Strengths
- Areas are cut so they don't overlap, in the order the ordinance uses.
- The ⓘ says which version of the law was read and that later changes may be missing.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
All fixed in the branch:
- "Apartments and condos" was broader than the ordinance, whose "multifamily" means five or more units and excludes
  student housing.
- The accessory-unit rule sat under "Not allowed anywhere", which read like a citywide ban, and left out the
  owner-in-the-unit rule.
- The day limit on approved rentals was shown only for historic districts.
- An area with a missing boundary would have read as a rule for the whole city. The table now leaves it out, and the
  page shows only `everywhere` rows as citywide.

### 🔵 Nits / suggestions (Minor)
- Fixed: the historic overlay is kept if the named-district layer is empty; the title claims a strictest area only
  when one ranks alone; the docs say how "historic district" was read.
- Open: the popup leaves out that a unit in a larger building needs the condo association's or manager's
  authorization ((c)(2)). It is in the docs.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #3102`; the rest of the issue stays open |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `ingestion.law_areas.boundaries` |
| dbt for transformations | Yes | Geometry is cut in dbt |
| Naming | Yes | `state_code` and `state` |
| Keys | Yes | PK and FK to `jurisdictions`; `rule_type` is checked by a test, as seeds carry no PK |
| Scope label matches filter | Yes | The title names the place whose law is drawn |
| Docs | Yes | `codified-law-storage.md`, `data-stories.md` |
| Telemetry and logging | Yes | |
| Scraping rules | Yes | Government sources; Municode returned a block page and was not read |

## Test Coverage
New tests cover the loader's paging and refusals, the seeds, the API route and the layer. Run locally: 1,776 package and
API tests, 1,045 map tests, `tsc`, a production build, and `dbt build` of the new models. The docs build runs in CI.

## Verdict
approve-with-nits. Nothing has to change before merge.
