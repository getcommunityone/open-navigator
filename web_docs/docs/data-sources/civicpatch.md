---
title: "CivicPatch Civic-Data (local and county officials)"
description: "CC0 directory of local, county and school-board officeholders from CivicPatch and CivicMirror, loaded to bronze and served in contact_official."
tags: [officials, county, municipal, school-board, cc0]
---

# CivicPatch Civic-Data (local and county officials)

**Source:** [CivicMirror/Civic-Data](https://github.com/CivicMirror/Civic-Data), the shared dataset of
[CivicPatch](https://civicpatch.org) and [CivicMirror](https://civicmirror.app). **License:** CC0 (public domain).
Credit: CivicPatch / CivicMirror. It is a volunteer-reviewable directory of officeholders keyed by OCD ids, one YAML file
per membership, person, organization, post and jurisdiction under `data/us/<st>/<kind>/<tier>/`.

## How it loads

| Step | Where |
| --- | --- |
| Clone (shallow) | `data/cache/civicpatch_civic_data` |
| Loader | `python -m ingestion.civicpatch.civic_data --root <path> [--dry-run]` (upserts, never drops or truncates) |
| Bronze | `bronze.bronze_officials_civicpatch_membership` (PK `membership_id`), `..._person` (PK `person_id`), `..._organization` (PK `organization_id`, with the jurisdiction's OCD division, name, website, tier, state) |
| Staging | `stg_civicpatch__person`, `stg_civicpatch__official` (one row per membership; county, municipal and school tiers) |
| Mart | `contact_official`, third union leg: `id = 'civicpatch:' || membership_id` |

`office` comes from the tier: county gives `county`, municipal gives `government`, school gives `school_board`.
`is_current` is true when there is no end date or the end is not before today (ends are partial dates: `2029`, `2029-05`).
The seat label is served as `district`; `verification.status` and the source's retrieved date stay in
`stg_civicpatch__official` (`verification_status`, `source_retrieved`) for an "as of" line.

## Counts (clone of 2026-12-08, last upstream commit 2026-11-01)

| | Rows |
| --- | --- |
| Memberships | 41,534 (county 5,716, municipal 20,569, school 10,351, plus state, federal, special districts and others, loaded to bronze but not served) |
| People | 47,854 |
| Current in `contact_official` | county 5,483, municipal 20,260, school board 10,288 |
| With an office phone (current) | county 1,455 (all Mississippi), municipal 125, school 1 |
| With an email (current) | municipal 63, county 0, school 0 |

By state, the most current rows are MA, TX, VT, NC, MS and SC.

## Caveats

- **Texas county officers are 2024 election winners** (Texas Secretary of State winner listing), not a checked 2026
  incumbent. Offices not on the 2024 ballot are missing, not vacant. They have no phone or email, so the officials
  contact list leaves them out.
- **Many records are machine-extracted** (31,000 of the people) or unverified (15,000); only about 1,800 are
  volunteer-verified. Say so where they are shown.
- **Contacts are rare.** The API serves only officials with a phone or email, and the public view blanks the email of a
  former official and any free-mail address (see [Take action](../development/take-action.md)).
- Six memberships point to a person file that is missing; staging drops them.
