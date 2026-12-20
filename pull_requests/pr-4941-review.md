---
pr: 4941
issue: 4937
verdict: approve-with-nits
reviewer: Claude (read-only review agent, Sonnet)
date: 2026-12-20
---

# PR #4941 review: cities and towns before school districts

## Blocking
None.

## Should fix
None.

## Checked
- **Ordering.** `plan_passes` runs every wanted entity outside `LATE_ENTITIES` through `run_plan`, then one pass over every state per `LATE_PASSES` group (school districts, then special districts). No school district can run before any state's cities or towns, in either `checked` or `launch-first` order.
- **Launch set.** `launch_set_sql` (load_missing_county_channels.py:146-153) matches only counties and cities, so `--launch-only` and the "only" pass never held school districts. Dropping them from the first pass changes nothing there.
- **Subsets.** `--entities school_districts` gives a single pass. `cities,school_districts` runs cities, then school districts. No pass is duplicated or dropped.
- **Callers.** `plan_passes` is called only in `main`. The Batch jobs launcher (`api/routes/batch_jobs.py:_discover_argv`) never passes `--entities` or `--order`, so it gets the new default order with no code change.
- **Rank.** `best_first` ranks county, city, town or township, school district, special district. `test_discover_speedup_4586.py` asserts it.
- **Tests.** The two pass-order files pass (50). The whole scrapers suite passes: 1670 passed, 2 skipped.
- **Rubric scans.** No secrets, no fabricated served data, no personal data, no database writes.

## Nits
1. Two test names still said only "special districts". Fixed on the branch: they now name school districts too.
2. `test_no_school_district_before_every_states_cities_and_towns_4937` covers only `checked` order. `launch-first` is covered by its own test.
3. One run now loops over each state three times (first pass, school districts, special districts), which repeats the VPN check and the per-state setup. This is the same cost as the existing special-districts pass.
4. The `--entities` help text doesn't mention the pass order. Cosmetic only.
