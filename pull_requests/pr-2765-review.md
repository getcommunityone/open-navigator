---
pr: 2765
branch: feat/2753-community-governing-body
title: "feat(dbt): link each Census community with no government to the town or county that governs it"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: coordinator (Claude Code), against .claude/review-rubric.md
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: link each Census community with no government to the town or county that governs it

## Summary

Closes #2753. Census county-subdivision boundaries are loaded beside state, county and place.
`int_jurisdiction_governing_body` gives each place with no government a governing body (the active town or township
holding at least half its area, else the county holding most of it). `jurisdictions` serves
`governing_jurisdiction_id` and `governing_basis`. The crawl plan skips Census FUNCSTAT S, F, I and N places.
Decision page: `web_docs/docs/development/community-governing-body.md`.

## Scans
- **Secrets:** none in the diff.
- **Fabricated data in a served path:** none. Both new columns come from Census boundaries; nulls stay null.
- **Personal data:** none (places only).
- **Destructive data changes:** none. Additive bronze rows (cousub layer), a new intermediate table, two new
  nullable mart columns. Row count unchanged (82,921).

## Checks
- `dbt build --select stg_census_boundary`, then `int_jurisdiction_governing_body jurisdictions`: all model tests
  pass. Two errors are relationships tests on `gold.alpr_local_group`, which isn't built locally (unrelated).
- `pytest tests/test_batch_job_plan.py`: 10 passed. `models.odcs --check`: current. Ruff: no new findings.
- Live crawl plan (MA, VA, TN): the communities drop out, Arlington County stays.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits (left, with reasons)
1. **`jurisdictions` now needs `bronze_census_boundary`.** A warehouse without that table can't build the mart.
   Every build that publishes runs on the local warehouse, which has it, and CI doesn't build marts. Noted in the
   decision page's lineage (the loader command).
2. **The bronze-only fallback in `fetch_batch_plan_jurisdictions`** (used only when the main query fails) doesn't
   filter by FUNCSTAT, because it has no join to `int_jurisdictions`. It warns loudly when it runs. Left as is.
3. **Other ways videos land on a community** (channel catalog `auto` source via `int_events_channels`) aren't changed
   here. Moving and preventing those is #2761 (and #2749).
4. **A community split between towns** (14 places with no town holding half its area, such as Levittown, PA) goes to
   its county. That's a deliberate, documented choice.
