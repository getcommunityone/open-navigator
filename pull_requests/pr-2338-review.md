---
pr: 2338
branch: feat/2310-gov-shelter-layers
title: "feat(shelters): add government open-data shelter layers to homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(shelters): add government open-data shelter layers to homeless_resource

## Summary
This PR adds 26 agency-published ArcGIS shelter layers. A seed lists them, a loader writes their features to bronze,
and a staging model maps each layer's own field names. The mart adds them as source `gov_open_data` (872 rows).
Domestic violence locations are withheld in two ways:
- for the whole layer the seed marks;
- for any row whose own categories say domestic violence services.

Approve.

## Scope of Change
- Files changed: 12, plus this review
- Areas touched: packages/ingestion, dbt_project (seed, staging, mart, contract), web_docs

## CI Status
CI runs on the head commit. Required checks must be green before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. Every row is a published government feature, and each credits its agency and layer URL.
- **Personal data:** clean.
  - These are shelter records published by government agencies.
  - Any staff names a layer carries stay in bronze `properties`; the mart serves name, address, phone and website only.
- **Destructive changes:** none. The bronze table is created with `IF NOT EXISTS`, and loads are upserts.

## Strengths
- Each layer's field mapping lives in a seed with a short reason, rather than being hard-coded in SQL.
- While checking, two Georgia layers turned out to be mapped to the geocoder's empty `PlaceName` field. They were
  remapped to their real name fields, which brought named rows from 696 to 872.
- The domestic violence rule also reads each layer's categories. That caught 19 LA County domestic violence
  services that a layer-level flag alone would have missed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **Shelter tag is broad.** Every `gov_open_data` row is tagged `shelter`, but LA County's layer is "shelters and
  services" and includes some food and clothing sites, and Bend's layer includes safe-parking sites. The layer
  titles justify the tag. Narrow it if the place page shows misleading pins.
- **Terms not stated.** Several layers say "not stated" for their terms. That is government open data published
  for the public, and the seed records it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2310. Branch `feat/2310-gov-shelter-layers`; the PR says `Closes #2310`. |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | `python -m ingestion.shelters.open_data` |
| dbt for transformations | ✅ | |
| Keys | ✅ | Bronze PK; seed `layer_id` unique; staging uniqueness test and an FK test to the seed. |
| Scraping rules | ✅ | Public government layers, sent as open-navigator, 2 s apart; 403 or 429 stops a layer. |
| ODCS contract | ✅ | Regenerated. |
| Docs | ✅ | `homeless-resources.md` |
| Tests | ✅ | 6 new tests; 23 in total pass. |

## Test Coverage
- 23 tests pass.
- `dbt build`: PASS=35, ERROR=0.
- The load returned 886 features from 26 of 26 layers, each count matching the seed.

## Verdict
approve
