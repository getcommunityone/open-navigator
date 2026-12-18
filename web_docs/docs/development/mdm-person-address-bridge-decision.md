---
title: No person-to-address MDM bridge
description: Decision for #4190 — do not build or serve a mart that links private parcel owners to home addresses.
---

# No person-to-address MDM bridge

Issue: [#4190](https://github.com/getcommunityone/open-navigator/issues/4190). Decided 2026-12-18 for the overnight
backlog: **remove** `mdm_bridge_person_address`; do not fix its broken join.

## Why

`AGENTS.md` (Privacy and data ethics) says we never enrich a private person with a home address. The mart joined
parcel-owner people in `int_persons__unioned` to situs addresses in `int_addresses__clustered`, which is exactly that
enrichment in a gold/serving layer. Keeping source parcel rows whole in bronze is fine (#2313); linking a private
owner's name to a property address for search or browse is not.

The join was also broken on its own terms (`source_pk` is `id#owner_index` on the person side and `id` on the address
side), so the bridge could never return a row. That made the privacy risk latent, not proof it was safe to keep.

## What we did

- Deleted `dbt_project/models/marts/mdm_bridge_person_address.sql` and its contract in `_mdm_marts.yml`.
- Dropped its `protected_after_drop` tag and Neon-selector exclusion (the model is gone).
- Listed it in `RETIRED` for the #1825 tag test so the 2026-11-30 plan list stays historical.
- Left organization↔address (`mdm_bridge_org_address`) and person↔jurisdiction (`mdm_bridge_person_jurisdiction`) alone:
  those are not private home-address enrichment.

## Warehouse leftover

If a local or Neon database still has a `mdm_bridge_person_address` table from an earlier build, the owner may drop it
when convenient. This change only removes the model from the project so dbt will not rebuild it.

## See also

- [Privacy and data ethics](privacy-and-data-ethics.md)
- [Entity resolution (MDM)](../dbt/entity-resolution-mdm.md)
