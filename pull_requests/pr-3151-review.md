---
pr: 3151
branch: fix/2771-mojibake-place-names
title: "fix(dbt): repair accented place names garbled in jurisdictions (#2771)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: fix(dbt): repair accented place names garbled in jurisdictions (#2771)

## Summary

**Root cause:** the Census gazetteer downloader (`scrapers.census.download_census_gazetteer`) and the county loader
(`ingestion.census.counties`) decoded UTF-8 files as latin-1. That put 280 garbled names into bronze (17 counties, 80
municipalities, 3 school districts, 180 townships; read-only SELECT, 2026-12-11).

**Fix:**
- Both loaders now read UTF-8 first, falling back to latin-1 only for a file that isn't valid UTF-8, with a pytest.
- A guarded `repair_mojibake` macro repairs existing bronze names in `int_jurisdictions`.
- A singular dbt test fails on `Ã`/`Â` in `jurisdictions.name`, `display_name` or `county_name`.

## Scope of Change

Two loaders, one macro, `int_jurisdictions.sql` (one line), one singular dbt test and one pytest. No column changes
and no schema.yml or ODCS change.

## CI Status

Required checks were running at review time; merge waits for them. Agent run:
- pytest: 2 passed.
- `dbt parse` and `dbt compile` (int_jurisdictions and the new test): clean.
- The new dbt test was not run: `public.jurisdictions` is still garbled until it is rebuilt, and another dbt run was
  active.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. Names are repaired from their own bytes, nothing is invented.
- Personal data: none (place names).
- Destructive data changes: none. Nothing was rebuilt or deleted, and bronze is untouched.

## Verification (coordinator)

- **Keys are stable.** `jurisdiction_id` comes from the raw bronze name (`int_jurisdictions.sql:343`,
  `bronze.jurisdiction_id_from_place(t.name, t.geoid)`), before the repaired `name` is selected, so today's IDs don't
  move. After a re-download, bronze holds correct names. The slug function gives the same ID for both spellings:
  `bayam_n_municipio_72021` for "BayamÃ³n" and "Bayamón", and `pe_uelas_municipio_72111` for "PeÃ±uelas" and
  "Peñuelas" (SQL, 2026-12-11). So the keys other tables use stay stable.
- **The test checks the right columns.** `county_name` is `j.name` for counties (`jurisdictions.sql:163-166`).
  `display_name` is `COALESCE(override, j.name)`, and the override seed holds no `Ã`. So all three columns come out
  clean after a rebuild.
- **The macro can't raise.** Its regex accepts only well-formed UTF-8-as-latin-1 sequences, so `convert_to`/`convert_from`
  can't fail. The agent checked that all 280 garbled names repair and that clean names pass through unchanged.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. The site keeps showing "BayamÃ³n" until `jurisdictions` is rebuilt (the next nightly, or a named rebuild). Until
   then the new singular test fails if someone runs it alone against the stale mart.
2. Downstream models that match on the place name (website and channel attribution) will now see the correct
   spelling. That should improve matches, but it's a behaviour change worth watching in the first nightly after merge.

## Verdict

**approve-with-nits**
