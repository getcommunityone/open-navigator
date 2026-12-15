---
pr: 3869
branch: feat/2898-legislative-item-sine-die
title: "feat(dbt): a bill that died at sine die without passing a chamber is failed"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-15
reviewer: cloud worker 3 (self-review against .claude/review-rubric.md)
verdict: approve-with-nits
---

# PR Review: sine die in legislative_item (#2898)

## Summary
A bill whose last action is the session ending (`sine die`), with no OpenStates passage vote, is now `failed` instead of null. One with a passage vote stays null. The federal, PR and DC decision is written down (all stay out for now, no contract change). Unit tests pass on a local Postgres. Held for the owner's dbt rebuild (`hold: dbt rebuild`), so not merged.

## Scope of Change
- `dbt_project/models/marts/legislative_item.sql`: `left join stg_openstates__bill` on `ocd_bill_id`; `raw_map` gets the sine-die fallback.
- `dbt_project/models/marts/_schema_legislative_item.yml`: unit tests (new input, new row, changed expectation).
- `web_docs/docs/development/legislative-item-model.md`: decision section.

## CI Status
CI doesn't run dbt. `dbt parse` and the three `legislative_item` unit tests were run in the session (local Postgres 16, dbt 1.12.8).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The status comes from the record's own last action and passage date.
- Personal data: none.
- Destructive changes: none. The table rebuild is normal dbt; grain and key are unchanged (`stg_openstates__bill` is one row per `ocd_bill_id`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `stg_openstates__bill` is a staging relation joined from a mart. That is allowed here (`topic_legislation_bill` does the same), but it adds a scan of that relation to each build. Check the build time on the local warehouse.
- A last action that the seed maps (for example "failed ... sine die") keeps the seed's status; the fallback only fills a null.
