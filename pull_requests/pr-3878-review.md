---
pr: 3878
branch: feat/3128-care-location-model
title: "feat(dbt): care_location mart with hospitals and health centers for the Care locations layer"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(dbt): care_location mart

## Summary
This PR adds the first slice of #3128 (Refs). The `care_location` mart has HRSA health centers (from `homeless_resource`) and HIFLD hospitals, each placed in its county by point-in-polygon. It follows the issue's contract (PK `care_location_id`, FK `jurisdiction_id` → `jurisdictions`) and is published to `public`. SAMHSA treatment waits for the terms check in #2588. The reviewer checked every column and type, the UNION ALL order and types, the contract types, the FK target's uniqueness, the PostGIS calls, the state macro and both `publish_public_serving` entries, and found nothing that would fail `dbt build`. **dbt change: on hold (`hold: dbt rebuild`). The agent doesn't merge it.**

## Scope of Change
- Files: `care_location.sql`, `_schema_care_location.yml`, `macros/publish_public_serving.sql` (two lines), `web_docs/docs/development/health-care-layer.md`.

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks (CI doesn't build dbt) |
| Local `dbt parse --no-partial-parse` | passes |
| `dbt ls --select care_location+` | no downstream models |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every row comes from HRSA or HIFLD, and there are no counts in the doc until the first build.
- Personal data: clean. Facilities only, and withheld locations (domestic violence shelters) can't enter, because only health centers are taken from `homeless_resource`, minus withheld rows.
- Destructive changes: none. It is a new table, and the publish list is additive.

## Strengths
- Reuses `homeless_resource`'s county placement for health centers, and the same Census boundary method for hospitals.
- Treatment stays out until #2588, as the issue requires, and `accepted_values` already allows it.
- Uses the same state-scoped publish entry as `homeless_resource`.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Low confidence: the dedup key is `'hifld:' || source_id`, while staging's grain is `(source_dataset, source_id)`. Only the hospital dataset feeds this model, so a collision is unlikely. If more HIFLD datasets are added, put the dataset in the id.
- HIFLD `state` is truncated to 2 characters in staging. A source that spelled out state names would be cut wrongly. That belongs to the staging model, not this PR.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Transformations in dbt | ✅ |
| PK and FK declared on a public model | ✅ |
| `state_code` and `state` both present; `website_url` name | ✅ |
| No dim_/fact_ names | ✅ |
| Docs with the change | ✅ `health-care-layer.md` |
| dbt PR not merged by agent | ✅ `hold: dbt rebuild` |

## Test Coverage
Unique and not-null key, accepted values for `kind` and `source`, `relationships` to `jurisdictions`, and not-null coordinates through the enforced contract.

## Verdict
approve-with-nits. Leave it for the owner's dbt rebuild before merging.
