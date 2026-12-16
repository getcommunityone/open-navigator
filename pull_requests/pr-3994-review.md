---
pr: 3994
branch: feat/2481-jurisdiction-contact-mart
title: "feat(dbt): jurisdiction_contact mart for city hall phone and email"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: feat(dbt): jurisdiction_contact mart for city hall phone and email

## Summary
Adds `jurisdiction_contact` (one row per place; PK `jurisdiction_id`, FK to `jurisdictions`) from the league
directory, published to `public` with its data contract, the relation `/api/officials/contacts` already reads.
The review found a window function in `WHERE` (invalid in Postgres); fixed in this PR. The compiled SQL was then run on
stub tables in a throwaway Postgres: an ambiguous name and a place two league rows resolve to both give no row. Held
for the owner's dbt rebuild.

## Scope of Change
- Files changed: 8 (model, schema.yml, staging source columns, publish macro, ODCS contract and product, take-action.md, this review)
- Areas touched: dbt_project, web_docs
- Range reviewed: `origin/main..feat/2481-jurisdiction-contact-mart`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit; merge held (`hold: dbt rebuild`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. City hall phone and email are an office's official contacts; no private person; nothing invented; no deletes.

## Strengths
- Strict one-to-one match (GEOID, else exact name, unique both ways), so no row is better than a wrong number.
- `dbt parse`, `dbt compile` and `python -m models.odcs --check` pass.

## Findings
### 🔴 Blocking (Critical)
None (the window-in-WHERE error was fixed in this PR before this review was written).
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Add `jurisdiction_contact` to the Neon sync list once it exists in gold.
- The strict match drops some places the API's looser name join could reach; spot-check after the rebuild.

### Found and fixed after the first build (16 Dec 2026)
- 434 emails were the `[email protected]` text a site shows when it hides an address, and 6 phones began with an
  empty `( )`. Both are handled in the model now, and a unit test covers them (it fails on the earlier SQL). A place left
  with neither a phone nor an email gets no row.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| dbt for transforms, no dim_/fact_ | ✅ |
| PK and FK constraints on a public model | ✅ |
| state_code and state | ✅ |
| Data contract current | ✅ |
| Docs with the change | ✅ take-action.md |

## Test Coverage
Schema tests: unique, not_null, relationships on the key; phone-or-email expression test. Stub-table run of the
compiled SQL (throwaway Postgres, not committed).

## Verdict
approve-with-nits (held: `hold: dbt rebuild`)
