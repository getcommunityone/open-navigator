---
pr: 3863
branch: feat/2173-ballot-meeting-lean-compare
title: "feat(ballot): list states where meeting lean and ballot results disagree, for review"
author: cloud worker 1 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(ballot): list states where meeting lean and ballot results disagree, for review

## Summary
Adds the gold-only review model `ballot_meeting_lean_compare` with PK, FKs and tests, and documents it. Verified by
running the compiled SQL on stub tables in a throwaway Postgres. Not served. Held for the owner's dbt rebuild.

## Scope of Change
- Files changed: 3 (model, schema.yml, ballot-measures-data.md)
- Areas touched: dbt_project, web_docs
- Commits: 48df828 feat(ballot): list states where meeting lean and ballot results disagree, for review (#2173)
- Range reviewed: `origin/main..48df828`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit; merge held (`hold: dbt rebuild`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. Aggregates of AI readings only, no person; nothing served; no deletes.

## Strengths
- The 5-meeting floor keeps thin readings out of the comparison.
- The polarity assumption is stated in the model, schema and doc, and the list is review-only.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Summing `for_only_meetings` across a topic's propositions can count a meeting once per proposition; acceptable for a
  review list, noted for whoever reviews rows.
- The story quality report link is left for a later slice (stated in the PR).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `Refs #2173` |
| Conventional Commits | Pass | |
| dbt for transformations | Pass | |
| Naming | Pass | `state_code` and `state`; no dim/fact |
| Keys | Pass | PK and FKs declared (gold; not in public) |
| Calendar years | Pass | `election_year` integer |
| Docs | Pass | |
| Tests | Pass | dbt tests + stub-table run |

## Test Coverage
`dbt parse`, `dbt ls`, and the compiled SQL on stub tables (5 cases). Warehouse build not run (no warehouse here).

## Verdict
approve-with-nits; held for the owner (`hold: dbt rebuild`).
