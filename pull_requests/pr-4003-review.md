---
pr: 4003
branch: feat/1260-county-political-context-mart
title: "feat(dbt): county_political_context mart from 2024 presidential returns and RUCC 2023"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2, the session that wrote the change)
verdict: approve-with-nits
---

# PR Review: feat(dbt): county_political_context mart from 2024 presidential returns and RUCC 2023

## Summary

Staging for the #3965 bronze tables and the county mart #1260's contract names, with PK, FK and schema tests. Held
with `hold: dbt rebuild` for the owner: it adds dbt models.

## Scope of Change

- Files changed: 7, plus this review
- Areas touched: dbt (staging, marts), web_docs
- Range reviewed: `origin/main..feat/1260-county-political-context-mart`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Missing results or codes stay null; nothing is filled in.
- **Personal data:** none; county aggregates only.
- **Destructive changes:** none; three new models, nothing dropped.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### License and credit (16 Dec 2026)

The returns are CC0 1.0, and Harvard Dataverse asks for credit by citation. The exact citation from the dataset page
(version 20) is now in the docs, the provider terms and a new `election_citation` column, so anything that shows the votes
can show it.

### 🔵 Nit (Minor)

- The issue's "FK from data_center_comment via jurisdiction county" isn't declared yet: `data_center_comment` has no
  county column. The PR body and the docs say how comments join today, and list the FK as the next slice.
- `margin_pts`' sign (positive = Republican) is a choice; it is in the column description and the docs.
- Shares are of all presidential votes, not the two-party vote; also documented.

## Compliance

| Rule | Result |
|---|---|
| Issue first | Branch `feat/1260-…`, `Refs #1260` |
| dbt for transformations | yes; the loaders only land raw rows |
| Naming | `state_code` and `state` both present; no `dim_`/`fact_` |
| Keys | PK `county_fips`; FK `jurisdiction_id` → `jurisdictions`, contract enforced |
| Calendar years | `year` integer in staging |
| Docs | county-political-and-rural-context.md |
| Tests | 19 dbt tests. The SQL was run on synthetic rows in a throwaway Postgres (TOTAL vs modes, null fills, unmatched FIPS) |
| dbt DAG | new leaf models; `dbt ls --select county_political_context+` lists only its own tests |

## Second pass: built on the local warehouse, 2026-12-16

The first build showed four counties wrong or missing because of how the source codes them. All are fixed in
`stg_mit__county_president`, with a unit test (`stg_mit_county_president_counts_each_vote_once`).

| Place | Before | After |
|---|---|---|
| Anchorage, AK (02020) | one Alaska election district's 7,267 votes | blank: Alaska reports by district, not county |
| Jackson County, MO (29095) | 193,729 votes, Kansas City's left out | 318,017 votes |
| Oglala Lakota County, SD (46102) | blank, the source uses its old code 46113 | 3,062 votes |
| All counties | 153,008,600 votes | 153,111,437 votes |

- 3,222 rows, 3,104 with a result. Blank: Alaska (30), Connecticut (9, the source uses the old counties), Puerto Rico
  (78, no presidential vote) and Kalawao, HI (1).
- The national change equals the sum of the county changes (+124,288 + 3,062 - 24,513).
- 36 of 36 build steps and tests pass.

## Verdict

approve-with-nits. The rebuild the hold was for is done, and the owner asked for the held rebuild PRs to be built,
compared and merged.
