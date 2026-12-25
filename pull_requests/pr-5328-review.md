---
pr: 5328
issue: 5271
branch: fix/5271-census-place-trends-vintages
title: "fix(census): list only populated vintages in place_trends files"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

## Summary

`build_place_trends_for_state` used to write `vintages = [str(y) for y in years]`. A year was listed even when no
parquet existed for it, or when every value was a Census suppression marker. Readers then saw empty years.

The PR now records each vintage that holds at least one non-`None` parsed figure in `years_with_data`. It builds
`vintages` from `years` filtered by that set. It adds `test_census_place_trends_5271.py`. The change is small and
confined to `packages/ingestion`. Nothing in `scripts/` is touched.

## Rubric

| Check | Result |
|---|---|
| Secrets | None in the diff. |
| Fabricated data | None. The change only removes unpopulated years. No stand-in values are added. The test values (38000, 50000) are fixtures under `tests/` and don't reach a served path. |
| Personal data / privacy | None. Place names are public Census geography. |
| Nonprofit / neutral | Not applicable. |
| Destructive / bulky | None. No deletions and no committed data files. |
| New Python in `packages/` | Yes. The edit is in `ingestion.census`, and the test is under `packages/ingestion/tests`. |
| dbt for transformations | Not applicable. This is the static-export step in ingestion. |
| Naming, keys, calendar years | Vintages stay strings on the wire, which matches the rule. |
| Conventional Commits | The tip commit `fix(census): ...` conforms. The branch is `fix/5271-...`, which matches. |
| Issue first | The branch names #5271, and the PR says `Refs #5271`. I couldn't read the issue body here, so I didn't check that it has the four parts. |
| Docs with the change | Not needed. The output schema is unchanged. |

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits

1. **Order is preserved, not enforced.** The question was whether `vintages` stays sorted.
   - `vintages` is a filtered comprehension over `years`, so it keeps the caller's order. It is not sorted by the function.
   - The only call site passes `exported_years`. `exported_years` is appended in `years_plan` order. `years_plan` comes from `discover_county_parquet_years` or is a single year.
   - I did not open `discover_county_parquet_years`, so I did not confirm that it returns ascending years.
   - Order was already unenforced before this PR, so this isn't a regression.
   - Using `sorted(..., key=int)` would make the order explicit. The test could also pass an unsorted `years` list to pin the behaviour.
   - The test's input is already ascending, so it doesn't prove this.

2. **Null/sentinel handling is correct, but the test only covers one sentinel.**
   - `_parse_stat` maps `None`, NaN, empty, "null", "none", non-numeric, `-666666666` and `-555555555` to `None`.
   - `years_with_data` is updated only when the parsed value is not `None`.
   - A year with only sentinel or null values is therefore dropped.
   - Other sentinels (for example `-999999999`, `-888888888`, `-222222222`) are not mapped to `None` by `_parse_stat`. A year holding only those would still be listed. That is pre-existing and out of scope here. Consider an `action-item` if those sentinels occur in the ACS parquets.

3. **Sentinel rows still land in `byGeoid`.**
   - Rows are written into `by_geoid[...][slug][vy] = None` even when `val` is `None`.
   - A dropped vintage can therefore still appear as a `null` key in per-place series. Consumers must tolerate a key that isn't in `vintages`.
   - The test doesn't assert whether `"2023"` appears in the series with `None`.
   - Either skip writing `None`, or assert the intended shape.

4. **Cross-metric semantics.**
   - A year counts as populated if any metric has a figure for any place.
   - A year with, say, only one sparse metric is listed. This matches the stated goal ("at least one figure for some place"), but a comment saying so would help.

5. **The county trends builder may have the same bug.** `build_county_trends_for_state` takes the same `years` argument. I did not read its body. If it builds `vintages` the same way, it needs the same fix, or an `action-item` issue if that is out of scope.

6. **The test's last loop is weak.**
   - The final `any(...)` loop partly repeats the explicit `vintages == ["2012", "2022"]` assertion.
   - It also skips the `NAME` string key correctly but only because `NAME` isn't a dict. That is fine but fragile.

## Tests

- New file `packages/ingestion/tests/test_census_place_trends_5271.py`.
  - It uses `tmp_path` parquets for 2012, 2022 and 2023, with 2023 holding the `-666666666` sentinel. It passes the years `[2012, 2015, 2022, 2023, 2024]`.
  - 2015 and 2024 have no file, and 2023 has only a sentinel. All three must be dropped.
  - It asserts `vintages == ["2012", "2022"]` and checks the two real values.
- By reading the code, the test should pass. I could not run it because the sandbox blocked pytest. Neither pytest nor `ruff check` was run locally, so CI on `HEAD_SHA` is the evidence. Required checks (Backend Tests, and the rest) were not read for this review.
- It does not cover unsorted input, the `None`-key shape (nit 3) or the county builder (nit 5).

## Verdict

**approve-with-nits.** The fix does what the issue asks, and it doesn't add fabricated data, secrets, personal data or destructive changes.

- A vintage with only null or sentinel values is dropped. This holds for the two sentinels `_parse_stat` knows about.
- `vintages` follows the order of the caller's `years`. It is not sorted by the function.

Merge once the required CI is green.
