---
title: Organization pages for linked grantees
sidebar_label: Organization profile
---

# Organization pages for linked grantees (#1076)

`GET /api/organizations/{master_org_id}` is the organization page. On the local warehouse it reads
`mdm_organization`. That table is about 1.7 GB, so production does not copy it
([what Neon serves](./neon-serving-scope.md)). A grantee that exists only there returned 404, and its
Funded by section could not open.

## What is served

`organization_profile` is one row per `master_org_id` that `company_grant` links: the company, its
foundation, and the grantee when the grant mart resolved an EIN. Primary key `master_org_id`, foreign
key to `mdm_organization`. Columns are the identity the page shows: name, type, EIN, city, state,
website, the two source years, and `name_history` (so "Built from" can name the registries).

`first_seen_year` and `last_seen_year` are integers in the table. The API sends them as four-digit
strings.

Dollar figures are not on this table. Funds and Funded by still come from `GET /api/organizations/{id}/funding`,
which sums `company_grant.amount` as the 990 Schedule I filed it. A blank amount stays blank.

An id that `company_grant` does not link, or that is not in `mdm_organization`, is not in the projection.
The API returns 404 and the page says that organization isn't in our records here. Nothing is filled in.

The projection is not limited to the launch states. A grantee can be in any state, and the table is only
the linked ids, so it stays inside the Neon budget. `mdm_organization` itself stays off Neon.

## How the page chooses a row

1. The short-term rental and data center company satellites, when those tables are present (company detail
   the page already showed).
2. `mdm_organization`, when that table is present (the local warehouse).
3. `organization_profile`, when the full master is not present (the hosted site).

`publish_public_serving` publishes `organization_profile` into `public`. The Neon copy list
(`CIVIC_SERVING` in `packages/hosting/src/hosting/neon/sync_public_to_neon.py`) allow-lists it. The table
appears on the hosted site after the model is built and that copy runs. This change does not build the
warehouse.
