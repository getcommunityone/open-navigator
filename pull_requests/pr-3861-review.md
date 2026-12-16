---
pr: 3861
branch: feat/3104-law-rule-type-seed
title: "feat(dbt): law_rule_type seed for codified-law place rules"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (self-review against the rubric; a seed of seven rows and its schema file)
verdict: approve
---

# PR Review: feat(dbt): law_rule_type seed for codified-law place rules

## Summary

Refs #3104, first slice. The PR adds the `law_rule_type` seed exactly as `codified-law-storage.md` designs it: one row
per (`topic_slug`, `rule_type`) with `label`, `sort_order` and `palette_key`, holding the seven short-term rental rules.
It adds the seed's schema tests and a "Built" note on the design page. The seed feeds no model, so nothing downstream
changes and no rebuild is needed. It isn't an owner-only merge.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. The rows are category labels, not figures.
- **Personal data:** none.
- **Destructive changes:** none. The seed is new.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

Checked:
- `short-term-rentals` is a `curated_topics.query_id` (row 100003), so the FK test passes.
- `sort_order` values 1 to 7 are unique.
- The `palette_key` values are all in the accepted list.
- The column types are explicit.

## Nits
- No frontend constant maps `palette_key` roles to colours yet. That belongs with the map layer (#3102), which must
  draw its legend from these rows (ChartFrame rule).

## Checks
- `dbt parse` registers the seed and 9 tests. dbt packages came from their GitHub tags, because hub.getdbt.com is
  blocked here.
- Not run: `dbt seed` / `dbt test` (no warehouse in this session).
