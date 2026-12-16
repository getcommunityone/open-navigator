---
pr: 4025
issue: 2375
verdict: approve
---

# PR #4025 review

Reviewed against `.claude/review-rubric.md`.

## Summary
Adds `zip_centroid`, the ZIP search point `/api/health-centers/nearby` reads, from the Census ZCTA gazetteer with the
state from the HUD crosswalk, and publishes it. Unit test and both build paths (bronze absent and present) pass.
Verdict: approve. Held for the owner's dbt rebuild.

## Scope of Change
`dbt_project/models/marts/zip_centroid.sql` and its schema, `dbt_project/contracts/zip_centroid.odcs.yaml`, the ODPS
product, `publish_public_serving.sql` (served list), `sync_public_to_neon.py` (`CIVIC_SERVING`), and
`web_docs/docs/data-sources/homeless-resources.md`.

## CI Status
Read on the head commit; required checks must be green before the owner merges.

## Scans (secrets, fabricated data, personal data, destructive data changes)
None. Public-domain area centroids; no people; a ZIP is never stored by the API. New table only.

## Strengths
- No guessed point: a ZIP without a ZCTA has no row, and the API already says so.
- Stand-ins keep a build green before the bronze tables exist.
- PK declared, contract enforced, ODCS contract regenerated so the data-contract tests stay current.

## Findings
None blocking.

## Nits
- Neon budget: ~33k rows with 5 columns is a few MB; worth confirming on the first publish.

## Repo-Rule Compliance
Branch `feat/2375-zcta-loader-zip-centroid`, `Refs #2375`, Conventional Commits, `state_code` and `state`, docs
updated, held for the rebuild; no load run here.

## Test Coverage
`dbt parse`; `dbt test --select "zip_centroid,test_type:unit"`; `dbt run --select zip_centroid` (both paths);
`pytest packages/datamodels/tests/test_odcs.py packages/datamodels/tests/test_odps.py` and the serving-list tests.

## Verdict
approve
