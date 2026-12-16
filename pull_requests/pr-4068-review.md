---
pr: 4068
branch: feat/1090-bill-measure-mentions
title: "feat(dbt): bills and ballot measures feed business_mention"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1)
verdict: approve-with-nits
---

# PR Review: feat(dbt): bills and ballot measures feed business_mention

## Summary
Adds dbt staging for the two extraction bronze tables (empty until the paid run creates them), the `bill` and
`ballot_measure` legs of `int_business_mention__source`, the accepted values and regenerated ODCS contract, and the
quote-in-source test the issue asks for. The legs' column order matches `ai_rows` for the union. `dbt parse` couldn't
run in the sandbox; the contract tests pass. Held for the owner's rebuild. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 10 (+~260 / -8)
- Areas touched: dbt_project / web_docs
- Commits: c300d36 feat(dbt): bills and ballot measures feed business_mention
- Range reviewed: `a598a82..c300d36`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on GitHub; dbt isn't compiled in CI |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Empty-branch staging means no rows until real extraction; organizations are public entities.

## Strengths
- The same `business_id` rule as meeting mentions, so a business named in a meeting and a bill in one state is one row.
- The test reads the same text the extractor was given, so it checks the span rule end to end.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `doc_matched` computes `normalize_org_name` twice (select list and lateral); fine at the expected row counts.
- The test compares `subject::text` (jsonb rendering), so a subject span with an escaped quote character could be
  flagged falsely. Revisit if the run shows such rows.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/1090-…`, `Refs #1090` |
| Conventional Commits | Yes | |
| dbt for transformations | Yes | matching and quoting in SQL |
| Keys | Yes | business_mention PK/FK unchanged; staging has a unique-combination test |
| Naming | Yes | `state_code`; no dim/fact |
| No fabricated data | Yes | empty until loaded |
| Docs | Yes | `businesses-search.md` |
| dbt changes held | Yes | `hold: dbt rebuild` |

## Test Coverage
`pytest packages/datamodels/tests` 38 passed. `dbt parse` not run (dbt hub unreachable from the sandbox).

## Verdict
approve-with-nits; merge after the owner's dbt rebuild.
