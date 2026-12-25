---
title: Continuums of Care
description: Which Continuum of Care covers each county, city and township, HUD's referral contact for it, and how to reload both.
sidebar_label: Continuums of Care
---

# Continuums of Care

Issue: [#2355](https://github.com/getcommunityone/open-navigator/issues/2355).

A Continuum of Care (CoC) is the local planning body for homelessness help. Every part of the country that takes part in the
U.S. Department of Housing and Urban Development (HUD) program belongs to one, and each has a code such as `AL-500`. For
someone who needs shelter, the CoC's referral contact is a place to start when we list no shelter nearby.

## The source

Both lists are public layers on HUD's own open map service. They carry a no-warranty notice and no restriction on use.

| What | HUD layer | How current |
|---|---|---|
| Codes, names and areas | [Continuum of Care (CoC) Grantee Areas](https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/Continuum_of_Care_Grantee_Areas/FeatureServer/0) | Edited 19 August 2025; 387 CoCs |
| Referral contacts | [Local Employment Dynamics (LED) for COC Grantee Areas](https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services/LED_for_COC_Grantee_Areas/FeatureServer/1) | HUD's 2021 list; it gives a contact for 375 of the 387 current CoCs |

The current areas layer has contact columns, but all of them are empty. The older layer is the only HUD list we found that
gives these contacts (checked 24 December 2026). **The contact can be out of date, so anything that shows it must
show `contact_year` too.** A CoC with no contact on the list has none in our table; nothing is filled in.

## The tables

- `continuum_of_care`: one row per `coc_code`, with the name, state, contact and both source links.
- `continuum_of_care_jurisdiction`: one row per CoC and place, with the share of the place's area inside the CoC
  (`share_of_place`) and whether it is the place's main one (`is_main`).

Places are counties, cities and townships. HUD's areas are laid over the Census map. The two maps don't share edges exactly,
so an overlap under 5% of a place is left out. The main CoC is the one covering the most of the place, if that is at least a
quarter of it.

**HUD's map has gaps.** Some places are in no CoC on it: Baker, Dixie and Union counties in Florida, Logan County and most of
Pottawatomie County in Oklahoma, and some cities and townships elsewhere, such as Lower Paxton, Pennsylvania. We asked HUD's
own server about points in these places and it returned no area. They have no main CoC in our table, never a neighbour's.

A place can belong to a CoC numbered under another state: Russell County, Alabama is in the Columbus, Georgia one. States and school
districts are not matched.

## Where it shows

`GET /api/homeless-resources/continuum-of-care?jurisdiction_id=` gives a place's main CoC with its contact, and the help
tool's `find_help(need="shelter")` adds it as `local_contact` (#5239). Both carry the contact's year.

## Privacy

The contacts are staff acting in their role. We carry the office's title, phone and email. The person's name stays in the
raw table, and an email at a personal mail service is left out (16 of the 375 contacts we carry).

## Reloading

```bash
python -m ingestion.hud.continuum_of_care --dry-run   # read both lists, save nothing
python -m ingestion.hud.continuum_of_care             # about a minute, ten requests
```

Then build `stg_hud__continuum_of_care_area`, `stg_hud__continuum_of_care_contact`, `int_continuum_of_care_area_piece`,
`continuum_of_care` and `continuum_of_care_jurisdiction`. HUD changes the areas about once a year, when CoCs merge. A code
that has gone stays in the raw table and is left out of ours.
