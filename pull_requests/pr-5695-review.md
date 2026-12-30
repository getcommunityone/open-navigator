---
pr: 5695
branch: fix/5675-place-field-names
title: "fix(bronze): places in newer readings keep their words, and blank ones are filled"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 886f77ef55a2fe01969448c1426b3487945cc9c2
verdict: approve-with-nits
---

# PR Review: places in newer readings keep their words, and blank ones are filled

## Summary

Lighter readings name a place's words and kind differently, so 1,472 bronze places and 708 served ones were stored empty. One set of
macros now reads every name, and a step after each build fills the rows stored blank from their own reading.

## Scope of Change

| Area | Files |
| --- | --- |
| dbt | `macros/reading_place.sql` (new), `bronze_places_from_ai`, `int_event_place__reading` (new view), `event_place`, one data test |
| Tests | `test_reading_place_5675.py` (new), `dbt_sql.py` (two macros, `this` and `is_incremental`) |
| Docs | `entity-resolution-mdm.md` |

`event_place` has two direct readers, `event_decision_place` and `event_place_geocoded`; no column or grain changes for either.

## CI Status

Opened on 2026-12-30. Merge only when every required check is green on the newest commit.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

1. The city an address ends with is read by a pattern. Of the 53 light addresses with a comma, one ends with a store's name and is
   dropped for the word "Store"; another such name would be taken for a city. The lookup would then find nothing, which hides the
   place; it can't move it.
2. `event_place` runs its fill step on every build (about 6 seconds), also when nothing is blank.

## Bronze

Nothing is removed from bronze or replaced there. The fill step touches only rows whose words, address and lookup text are all
empty, and only from the reading with the same id and time. A test covers an id that came back on another reading, and a second run.

## Neutrality and privacy

- More home addresses get their words back in `event_place`, which isn't served. The served views go through `event_place_home` (#5561):
  an address nobody has checked is left out, and one that may be a home is served as its Census tract.
- Every address in the tests is made up.

## Verification

- 301 Python tests pass (four files), 35 of them new. The real SQL runs on a throwaway Postgres.
- On the local warehouse, read only: 105,016 places of full readings come out the same, 0 places are left without words, and
  all 708 blank `event_place` rows find their reading. 164 are street addresses; 9 of those have no city (a county's meeting).
- `dbt compile` passes for the three models.
- Not checked yet: the build itself. It runs on the local warehouse after the merge.
