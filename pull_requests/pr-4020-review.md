---
pr: 4020
issue: 2748
verdict: approve
---

# PR #4020 review

Reviewed against `.claude/review-rubric.md`.

## Summary
Adds the MTAS source, `stg_mtas__city` (with an empty stand-in until the first load) and `jurisdiction_office`,
which matches each MTAS city to a Tennessee jurisdiction by name, then a lone government, then MTAS's county, and
leaves the rest out. PK/FK declared; unit test passes. Verdict: approve. Held for the owner's dbt rebuild.

## Scope of Change
`dbt_project/models/staging/_staging.yml`, `stg_mtas__city.sql`, `_schema_stg_mtas.yml`,
`dbt_project/models/marts/jurisdiction_office.sql`, `_schema_jurisdiction_office.yml`,
`web_docs/docs/data-sources/mtas-city-directory.md`.

## CI Status
Read on the head commit; required checks must be green before the owner merges.

## Scans (secrets, fabricated data, personal data, destructive data changes)
None. City hall addresses and hours are public government offices, credited to MTAS with its note; no people.
New relations only.

## Strengths
- No guessing: three explicit match rules, and every other case is left out (CLAUDE.md, no fabricated data).
- The stand-in keeps a nightly build green before the load runs.
- `state_code` and `state` both present; entity naming; SQL only.

## Findings
None blocking.

## Nits
- Places named differently by MTAS and Census (a metro government's "balance" place, say) will be unmatched; the
  match-rate step should list them, and an override seed could follow if there are many.

## Repo-Rule Compliance
Branch `feat/2748-jurisdiction-office-tn`, `Refs #2748`, Conventional Commits, PK/FK on the public model, docs
updated in the same PR, held for the dbt rebuild.

## Test Coverage
`dbt parse`; `dbt run --select stg_mtas__city` (stand-in); `dbt test --select "jurisdiction_office,test_type:unit"`
(pass). Schema tests run on the owner's build.

## Verdict
approve
