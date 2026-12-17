---
pr: 4167
branch: feat/2897-facility-care-link-model
title: "feat(help): build the facility_care_link model over a hand-checked seed"
author: jcbowyer (opened by cloud worker 2)
reviewed_at: 2026-12-17
reviewer: coordinator
verdict: approve
---

# PR Review: feat(help): build the facility_care_link model over a hand-checked seed

## Summary

Adds the data layer under the existing `GET /api/help/care-links`: a header-only seed and the `facility_care_link`
mart, published to `public`. The mart keeps only links checked in the last 180 days, `https://` pages or a phone,
third-party links whose terms allow linking, and rows whose jurisdiction exists. The model was run on real Postgres
against every case. No link is made up: the seed stays empty until a person checks links by hand. Verdict: approve.
Held for the dbt rebuild.

## Scope of Change

- Areas touched: dbt_project (seed, mart, two singular tests, publish macro, contracts), tests/db, web_docs.
- Range reviewed: `origin/main...HEAD`.

## CI Status

| Check | Status |
|---|---|
| Frontend Build, Documentation Build, API Types, PR conventions | success |
| Backend Tests | the first run crashed with a segmentation fault in SQLAlchemy's OpenTelemetry hook, unrelated to this diff (no API or ORM code changed); filed as #4176 and run again |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The seed holds only its header, and the DB test's rows are labelled test-only (`.example`,
  555 numbers).
- Personal data: clean. These are facilities' public pages and official phones; nothing about a patient or reader.
- Destructive data changes: none.

## Strengths

- Each serving rule is a SQL filter with a dbt test, and the API applies the 180-day rule again.
- Third-party permission is a boolean column, so the rule can be tested.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `ccn` has no foreign key until the `hospital` mart exists (#2623). This is documented, as for `hospital_ed_time`.
- This PR and #4165 both add a line to the ODPS product file. Whichever merges second reruns
  `python -m models.odcs --write`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2897-…`, `Refs #2897` (the hand-checked links remain) |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | Empty seed |
| dbt for transformations | ✅ | |
| Naming | ✅ | `state_code` and `state` |
| Keys | ✅ | PK and FK to `jurisdictions` |
| Docs | ✅ | `help-agent-design.md` |
| Tests | ✅ | dbt tests and `tests/db/test_facility_care_link_model_2897.py` |

## Test Coverage

Run locally: the DB test (1 passed on real Postgres), `dbt parse` and `models.odcs --check`. The warehouse isn't
reachable from the cloud session.

## Verdict

approve. Held for `dbt rebuild`: run `dbt seed --select facility_care_link_seed`, build `facility_care_link`, then
`publish_public_serving`.
